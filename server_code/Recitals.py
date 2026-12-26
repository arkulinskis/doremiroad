"""A recital by link: a private page with a date, a programme and recordings (sound only, never pictures).

Two links, both random keys nobody can guess: the players' link takes recordings, the audience's link only listens.
    owner (account)   makes the recital, puts pieces on the programme or takes them off, sets the end date, deletes it
    player            a nickname and one piece at a time; gets a key that takes the recording back at any moment
    audience          title, date, programme and sound. No comments, no likes, no counts, no list of recitals anywhere
Nothing is on the programme until the owner puts it there. After the end date the page closes and the recordings are deleted.
Pieces: the Song Shelf (public domain) or the owner's own pieces, whose use the owner confirmed (Studio.piece_save).
"""
import datetime as dt
import hmac

import anvil.server
import anvil.tables as tables
import anvil.users
from anvil.tables import app_tables

from . import Shared as H
from . import Songs as SG
from .Studio import _fail, _user, limits

CLOSED = "This recital has ended, or its link was changed."
SECONDS = 90
MAX_DAYS = 60


def _day(v):
    try:
        return dt.date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _items(r):
    return sorted(app_tables.recital_items.search(recital=r), key=lambda x: (x["position"] or 0, x["created"]))


def _open(r):
    """True while the recital runs. The first look after the end date deletes the recordings."""
    if r["ends"] >= H.now().date().isoformat():
        return True
    for x in _items(r):
        x.delete()
    return False


def _find(column, key):
    if not isinstance(key, str) or not 20 <= len(key) <= 60:
        return None
    r = app_tables.recitals.get(**{column: key})
    return r if r is not None and _open(r) else None


def _item(x, owner=False):
    out = {"id": x.get_id(), "nick": x["nick"], "title": x["title"], "kind": x["kind"], "seconds": x["seconds"]}
    if owner:
        out["shown"] = bool(x["shown"])
    return out


def _mine(u):
    out = []
    for r in sorted(app_tables.recitals.search(owner=u), key=lambda r: r["date"], reverse=True):
        live = _open(r)
        out.append({"id": r.get_id(), "title": r["title"], "date": r["date"], "ends": r["ends"], "intro": r["intro"] or "", "open": live,
                    "listen": r["listen_key"], "play": r["play_key"], "items": [_item(x, True) for x in _items(r)]})
    return {"ok": True, "recitals": out, "limits": limits(u)}


def _own(rid):
    r = app_tables.recitals.get_by_id(rid) if isinstance(rid, str) else None
    return r if r is not None and r["owner"] == _user() else None


@anvil.server.callable
def recitals_mine():
    return _mine(_user())


@anvil.server.callable
@tables.in_transaction
def recital_save(rid, data):
    u = _user()
    data = data if isinstance(data, dict) else {}
    title, intro = H.text(data.get("title"), 60), H.text(data.get("intro"), 300)
    date, ends, today = _day(data.get("date")), _day(data.get("ends")), H.now().date()
    if len(title) < 2:
        return _fail("Give the recital a name.")
    if date is None or ends is None:
        return _fail("Pick the recital's date and the day it closes.")
    if ends < date or ends < today:
        return _fail("The closing day comes on or after the recital, and not in the past.")
    if (ends - today).days > MAX_DAYS:
        return _fail("A recital page stays open for %d days at most." % MAX_DAYS)
    row = {"title": title, "intro": intro, "date": date.isoformat(), "ends": ends.isoformat()}
    if rid:
        r = _own(rid)
        if r is None:
            return _fail(CLOSED)
        r.update(**row)
    else:
        lim = limits(u)
        running = [r for r in app_tables.recitals.search(owner=u) if _open(r)]
        if len(running) >= lim["recitals"]:
            return _fail("You have %d of %d recital pages open." % (len(running), lim["recitals"]), full=not lim["full"])
        app_tables.recitals.add_row(owner=u, listen_key=H.secret(), play_key=H.secret(), created=H.now(), **row)
    return _mine(u)


@anvil.server.callable
@tables.in_transaction
def recital_delete(rid):
    r = _own(rid)
    if r is None:
        return _fail(CLOSED)
    for x in _items(r):
        x.delete()
    r.delete()
    return _mine(_user())


@anvil.server.callable
@tables.in_transaction
def recital_new_links(rid):
    """New links for both: the old ones stop working at once."""
    r = _own(rid)
    if r is None:
        return _fail(CLOSED)
    r.update(listen_key=H.secret(), play_key=H.secret())
    return _mine(_user())


@anvil.server.callable
@tables.in_transaction
def recital_item(iid, what):
    """The owner's programme: what = "show", "hide", "up", "down" or "delete"."""
    x = app_tables.recital_items.get_by_id(iid) if isinstance(iid, str) else None
    if x is None or x["recital"]["owner"] != _user():
        return _fail("This recording was taken back.")
    if what in ("show", "hide"):
        x["shown"] = what == "show"
    elif what == "delete":
        x.delete()
    elif what in ("up", "down"):
        rows = _items(x["recital"])
        i = rows.index(x)
        j = i + (1 if what == "down" else -1)
        if 0 <= j < len(rows):
            rows[i], rows[j] = rows[j], rows[i]
        for n, r in enumerate(rows):
            r["position"] = n + 1
    return _mine(_user())


@anvil.server.callable
def recital_hear(iid, key=None):
    """One recording: the owner always, the audience only what is on the programme of their own link."""
    x = app_tables.recital_items.get_by_id(iid) if isinstance(iid, str) else None
    if x is not None:
        u = anvil.users.get_user()
        r = _find("listen_key", key)
        if (u is not None and x["recital"]["owner"] == u) or (r is not None and x["recital"] == r and x["shown"]):
            return {"ok": True, "kind": x["kind"], "ev": x["ev"], "audio": x["audio"]}
    return _fail("This recording isn't on the programme any more.")


@anvil.server.callable
def recital_open(key):
    """The audience's page."""
    if H.limited("recital_open", 120, 600):
        return _fail("Too many tries. Wait ten minutes.")
    r = _find("listen_key", key)
    if r is None:
        return _fail(CLOSED)
    return {"ok": True, "title": r["title"], "intro": r["intro"] or "", "date": r["date"], "ends": r["ends"],
            "items": [_item(x) for x in _items(r) if x["shown"]]}


def _choices(r):
    out = [{"key": "s:" + s["key"], "title": s["title"]} for s in sorted(SG.SONGS, key=lambda s: s["title"])]
    return out + [{"key": "p:" + x["key"], "title": x["title"]} for x in app_tables.pieces.search(owner=r["owner"]) if x["shared"]]


@anvil.server.callable
def recital_stage(key):
    """The players' page: what can be played, and how many places are left."""
    if H.limited("recital_open", 120, 600):
        return _fail("Too many tries. Wait ten minutes.")
    r = _find("play_key", key)
    if r is None:
        return _fail(CLOSED)
    return {"ok": True, "title": r["title"], "date": r["date"], "ends": r["ends"], "pieces": _choices(r),
            "left": max(0, limits(r["owner"])["items"] - len(_items(r)))}


@anvil.server.callable
@tables.in_transaction
def recital_send(key, nick, piece, kind, ev=None, media=None):
    if H.limited("recital_send", 12, 3600):
        return _fail("That's a lot of recordings for one hour. Try again later.")
    r = _find("play_key", key)
    if r is None:
        return _fail(CLOSED)
    nick = H.nickname(nick)
    if nick is None:
        return _fail("Type a first name or a nickname. No email address, link or phone number.")
    title = next((c["title"] for c in _choices(r) if c["key"] == piece), None)
    if title is None:
        return _fail("Pick a piece from the list.")
    rows = _items(r)
    if len(rows) >= limits(r["owner"])["items"]:
        return _fail("The programme is full. Tell whoever sent you this link.")
    row: dict = {"ev": None, "audio": None}
    if kind == "notes":
        row["ev"] = H.clean_events(ev, SECONDS * 1000 + 500)
        if row["ev"] is None:
            return _fail("That recording can't be used. Play at least four notes, %d seconds at most." % SECONDS)
        row.update(kind="notes", seconds=round(row["ev"][-1][0] / 1000.0, 1))
    else:
        got = H.clean_wav(media, SECONDS)
        if got is None:
            return _fail("That recording can't be used. Record between 1 and %d seconds." % SECONDS)
        row.update(kind="audio", audio=got[0], seconds=got[1])
    token = H.secret()
    app_tables.recital_items.add_row(recital=r, nick=nick, title=title, position=len(rows) + 1, shown=False, token_hash=H.digest(token),
                                     created=H.now(), **row)
    return {"ok": True, "token": token, "title": title}


@anvil.server.callable
@tables.in_transaction
def recital_take_back(token):
    """The player's own key deletes the recording, on the programme or not."""
    if not isinstance(token, str) or not 20 <= len(token) <= 60 or H.limited("recital_back", 30, 600):
        return _fail("This recording is already gone.")
    want = H.digest(token)
    for x in app_tables.recital_items.search(token_hash=want):
        if hmac.compare_digest(x["token_hash"], want):
            x.delete()
            return {"ok": True}
    return _fail("This recording is already gone.")
