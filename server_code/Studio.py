"""The teacher's studio: every student on one screen, homework with reasons, the teacher's own pieces and the practice diary.

Who may read what is decided here, never in the browser:
    a teacher     only the students of the teacher's own studio (needs an account)
    a student     needs no account: a nickname, the studio's code and a secret this browser keeps (only its hash is stored).
                  my_studio() returns the very same row the teacher gets, so a student or parent sees what is seen
    leaving       deletes the row, the homework in it and every diary recording
    nobody else   other teachers, guests and people with only the code get the same "not found" answer
What a student's row holds: minutes a day, what was cleared, stars, hard bars, homework. No email address, birthday, photo
or full name. The teacher's note about a student is private to the teacher and never leaves in a student's answer.
"""
import datetime as dt
import hmac

import anvil.server
import anvil.tables as tables
import anvil.users
from anvil.tables import app_tables

from . import Game as G
from . import Lifetime
from . import Music as M
from . import Shared as H
from . import Songs as SG
from . import lifetime_config as CFG

NO_STUDENT = "This student isn't in your studio."
NO_STUDIO = "No studio has this code. Check the letters with your teacher."
NO_PIECE = "This piece can't be opened here. Its owner may have removed it, or it is private."
LEFT = "This browser isn't in a studio any more."
DAYS_KEPT = 14
DIARY_MAX, DIARY_DAYS, DIARY_SECONDS = 6, 30, 60
HARD_LEAST = 3
MAX_TASKS = 6


def _fail(text, **more):
    return dict({"ok": False, "error": text}, **more)


def _user():
    u = anvil.users.get_user()
    if u is None:
        raise anvil.server.PermissionDenied("Please sign in.")
    return u


def limits(u):
    full = Lifetime.unlocked(u)
    return dict(CFG.STUDIO_FULL if full else CFG.STUDIO_FREE, full=full)


def _studio(u):
    return app_tables.studios.get(user=u)


def _students(st):
    return sorted(app_tables.studio_students.search(studio=st), key=lambda r: (r["nick"] or "").lower())


def _own_student(sid):
    """The student row, only when it belongs to the signed-in teacher's studio."""
    st = _studio(_user())
    row = app_tables.studio_students.get_by_id(sid) if isinstance(sid, str) and st is not None else None
    return row if row is not None and row["studio"] == st else None


def student_of(token):
    """The student row of this browser's secret, or of the signed-in account that joined."""
    if isinstance(token, str) and 20 <= len(token) <= 80:
        want = H.digest(token)
        for r in app_tables.studio_students.search(token_hash=want):
            if hmac.compare_digest(r["token_hash"] or "", want):
                return r
    u = anvil.users.get_user()
    if u is not None:
        rows = app_tables.studio_students.search(user=u)
        for r in rows:
            return r
    return None


# ---------------------------------------------------------------- what the teacher sees about one student

def snapshot(p, owner, jr, today):
    """The part of a player's progress a studio shows. Pieces the student brought for themselves stay out of it."""
    theirs = {r["key"] for r in app_tables.pieces.search(owner=owner)}
    days, cleared, runs, last = {}, [], 0, None
    for d in sorted(p["log"], reverse=True):
        if (today - dt.date.fromisoformat(d)).days >= DAYS_KEPT:
            continue
        v = p["log"][d]
        last = last or d
        days[d] = int(round(v["s"] / 60.0))
        runs += v["r"]
        for k in v["c"]:
            if k not in cleared and (not k.startswith("p:") or k.split(":")[1] in theirs) \
                    and (not k.startswith("b:p.") or k.split(":")[1][2:] in theirs):
                cleared.append(k)
    st = G.status(p, jr)
    at = next((t["name"] for t in jr if any(l["key"] in st["unlocked"] and l["key"] not in st["cleared"] for l in t["levels"])), "")
    hard = [h for h in G.hard_bars(p, 2) if not h["w"].startswith("p.") or h["w"][2:] in theirs]
    return {"days": days, "c": cleared[:24], "r": runs, "last": last, "k": p["daily"]["streak"], "s": st["stars"], "t": at,
            "hard": hard[:8], "songs": p["songs"], "pieces": {k: v for k, v in p["pieces"].items() if k in theirs}}


def _ticks(p, hw):
    done = set()
    for d, v in p["log"].items():
        if d >= hw["f"]:
            done.update(v["c"])
    return [k for k in hw["x"] if k in done]


def suggest(data, hw_open, today):
    """Up to three next tasks, each with the reason it was picked. The rules are plain so a teacher can judge them:
    a bar missed in most tries, no playing for a week, the next way to play a started song, then a new song."""
    out, taken = [], set(hw_open)

    def add(task, why):
        if task not in taken and len(out) < 3:
            taken.add(task)
            out.append({"task": task, "why": why})

    for h in data.get("hard") or []:
        if h["miss"] >= HARD_LEAST:
            add("b:%s:%s" % (h["w"], h["b"]), "%s missed in %d of the last %d tries" % (bar_name(h["b"]), h["miss"], h["of"]))
        if len(out) == 2:
            break
    week = [m for d, m in (data.get("days") or {}).items() if 0 <= (today - dt.date.fromisoformat(d)).days < 7]
    if not sum(week):
        add("d", "No playing in the last 7 days. The Daily Practice is a short way back in")
    order = []
    for k in data.get("c") or []:
        if k[:2] in ("s:", "p:") and k.rsplit(":", 1)[0] not in order:
            order.append(k.rsplit(":", 1)[0])
    order += ["s:" + k for k in data.get("songs") or {} if "s:" + k not in order]
    for ref in order:
        kind, key = ref.split(":")
        got = (data.get("songs") if kind == "s" else data.get("pieces")) or {}
        s = got.get(key) or {}
        if kind == "s" and key not in SG.SONG_BY_KEY:
            continue
        if s.get("learn") and not s.get("practice") and not s.get("perform"):
            add(ref + ":practice", "Learned note by note, not played in rhythm yet")
        elif s.get("practice", 0) >= 2 and not s.get("perform"):
            add(ref + ":perform", "%d stars at 70%% speed, not played at full speed yet" % s["practice"])
        elif kind == "s" and s.get("right") and not s.get("left"):
            add(ref + ":left", "The right hand is cleared, the left hand isn't")
        elif kind == "s" and s.get("right") and s.get("left") and not s.get("both"):
            add(ref + ":both", "Each hand is cleared alone, both together aren't")
        elif kind == "s" and s.get("perform", 0) >= 2 and not s.get("right") and not s.get("both"):
            add(ref + ":left", "The tune is at full speed. Its left hand is new")
    if len(out) < 2:
        songs = data.get("songs") or {}
        best = max([SG.SONG_BY_KEY[k]["level"] for k, v in songs.items() if k in SG.SONG_BY_KEY and v.get("perform")] or [1])
        for s in sorted(SG.SONGS, key=lambda x: x["level"]):
            if s["key"] not in songs and s["level"] <= best + 1 and s["shelf"] != "christmas":
                add("s:%s:learn" % s["key"], "A new song%s" % (" at the same level as what is finished" if songs else " to start with"))
                break
    return out


def bar_name(bar):
    return "Bar %s, %s hand," % (bar[1:], "left" if bar[0] == "l" else "right")


def row_view(r, today):
    """One student as the studio shows it. The student gets exactly this too (my_studio)."""
    data = r["data"] or {}
    hw = r["homework"]
    done = set(data.get("ticks") or []) if hw else set()
    week = []
    for i in range(6, -1, -1):
        week.append(int((data.get("days") or {}).get((today - dt.timedelta(days=i)).isoformat()) or 0))
    # "miss" and "of" travel with each bar so that a reason can always be checked
    return {"id": r.get_id(), "nick": r["nick"], "joined": r["joined"].date().isoformat(), "updated": r["updated"].isoformat(),
            "week": week, "minutes": sum(week), "days_played": len([m for m in week if m]), "runs": data.get("r") or 0,
            "last": data.get("last"), "streak": data.get("k") or 0, "stars": data.get("s") or 0, "at": data.get("t") or "",
            "cleared": data.get("c") or [], "hard": data.get("hard") or [],
            "homework": dict(hw, done=[k in done for k in hw["x"]]) if hw else None,
            "next": suggest(data, [k for k in (hw or {}).get("x") or [] if k not in done], today),
            "diary": len(app_tables.studio_diary.search(student=r))}


# ---------------------------------------------------------------- the teacher's side

def _home(u, today):
    st = _studio(u)
    lim = limits(u)
    out = {"ok": True, "studio": None, "students": [], "limits": lim, "pieces": _my_pieces(u)}
    if st is not None:
        out["studio"] = {"name": st["name"], "code": st["code"]}
        for r in _students(st):
            out["students"].append(dict(row_view(r, today), note=r["note"] or ""))
    return out


@anvil.server.callable
def studio_home(today=None):
    return _home(_user(), H.today_of(today))


@anvil.server.callable
@tables.in_transaction
def studio_save(name, today=None):
    """Open the studio, or rename it. The name is what students see: 'Ms. Lee', 'Tuesday piano'."""
    u = _user()
    name = H.text(name, 40)
    if len(name) < 2 or "@" in name:
        return _fail("Type the name your students know you by (not an email address).")
    st = _studio(u)
    if st is None:
        app_tables.studios.add_row(user=u, name=name, code=_free_code(), created=H.now())
    else:
        st["name"] = name
    return _home(u, H.today_of(today))


def _free_code():
    while True:
        c = H.code8()
        if app_tables.studios.get(code=c) is None:
            return c


@anvil.server.callable
@tables.in_transaction
def studio_new_code(today=None):
    """A new code: the old one stops working. Students who already joined stay."""
    u = _user()
    st = _studio(u)
    if st is None:
        return _fail("Open your studio first.")
    st["code"] = _free_code()
    return _home(u, H.today_of(today))


@anvil.server.callable
@tables.in_transaction
def studio_assign(sid, tasks, minutes=0, days=0, due_in=7, note="", today=None):
    """Give homework. While the last one is still due, new tasks are added to it; otherwise a new one starts."""
    r = _own_student(sid)
    if r is None:
        return _fail(NO_STUDENT)
    t = H.today_of(today)
    tasks = [k for k in dict.fromkeys(tasks if isinstance(tasks, list) else []) if valid_task(k, r["studio"]["user"])]
    if not tasks:
        return _fail("Pick at least one song, bar or level.")
    old = r["homework"]
    if old and old["d"] >= t.isoformat():
        done = set((r["data"] or {}).get("ticks") or [])
        keep = [k for k in old["x"] if k not in tasks]
        while len(keep) + len(tasks) > MAX_TASKS and any(k in done for k in keep):
            keep.remove(next(k for k in keep if k in done))   # finished tasks make room first
        if len(keep) + len(tasks) > MAX_TASKS:
            return _fail("%s already has %d open tasks, the most one homework holds." % (r["nick"], len(keep)))
        hw = dict(old, x=keep + tasks)
        if note:
            hw["n"] = H.text(note, 200)
    else:
        hw = {"v": 1, "t": r["studio"]["name"][:30], "n": H.text(note, 200), "f": t.isoformat(),
              "d": (t + dt.timedelta(days=max(1, min(14, G._int(due_in, 1, 14))))).isoformat(),
              "m": G._int(minutes, 0, 120), "k": G._int(days, 0, 7), "x": tasks[:MAX_TASKS]}
    r["homework"] = hw
    return dict(_home(_user(), t), given=len(tasks))


def valid_task(k, owner):
    """The same task names homework links use (client_code/homework.py), checked against what exists."""
    if not isinstance(k, str) or len(k) > 90:
        return False
    if k == "d":
        return True
    bits = k.split(":")
    if bits[0] == "l" and len(bits) == 2:
        return app_tables.levels.get(key=bits[1]) is not None
    if bits[0] == "s" and len(bits) == 3:
        return bits[1] in SG.SONG_BY_KEY and bits[2] in SG.MODES
    if bits[0] == "p" and len(bits) == 3:
        row = app_tables.pieces.get(key=bits[1])
        return row is not None and row["owner"] == owner and bits[2] in SG.MODES
    if bits[0] == "b" and len(bits) == 3:
        return bool(G.HARD_WHERE.match(bits[1]) and G.HARD_BAR.match(bits[2]))
    return False


@anvil.server.callable
@tables.in_transaction
def studio_clear_homework(sid, today=None):
    r = _own_student(sid)
    if r is None:
        return _fail(NO_STUDENT)
    r["homework"] = None
    return _home(_user(), H.today_of(today))


@anvil.server.callable
@tables.in_transaction
def studio_note(sid, note):
    """The teacher's private note. It is never part of what the student gets."""
    r = _own_student(sid)
    if r is None:
        return _fail(NO_STUDENT)
    r["note"] = str(note or "").strip()[:1000]
    return {"ok": True}


def _delete_student(r):
    for d in app_tables.studio_diary.search(student=r):
        d.delete()
    r.delete()


@anvil.server.callable
@tables.in_transaction
def studio_remove(sid, today=None):
    r = _own_student(sid)
    if r is None:
        return _fail(NO_STUDENT)
    _delete_student(r)
    return _home(_user(), H.today_of(today))


@anvil.server.callable
@tables.in_transaction
def studio_close():
    """Close the studio: every student's row and recording goes. The teacher's own pieces stay."""
    st = _studio(_user())
    if st is None:
        return _fail("You don't have a studio.")
    for r in app_tables.studio_students.search(studio=st):
        _delete_student(r)
    st.delete()
    return {"ok": True}


# ---------------------------------------------------------------- the student's side

def _by_code(code):
    code = "".join(ch for ch in str(code or "").upper() if ch.isalnum())
    return app_tables.studios.get(code=code) if len(code) == 8 else None


@anvil.server.callable
def join_peek(code):
    """The page a student or parent sees before anything is sent: whose studio this is."""
    if H.limited("join_peek", 30, 600):
        return _fail("Too many tries. Wait ten minutes.")
    st = _by_code(code)
    return _fail(NO_STUDIO) if st is None else {"ok": True, "name": st["name"]}


@anvil.server.callable
@tables.in_transaction
def join(code, nick, progress=None, today=None):
    if H.limited("join", 10, 3600):
        return _fail("Too many tries. Wait an hour.")
    st = _by_code(code)
    if st is None:
        return _fail(NO_STUDIO)
    nick = H.nickname(nick)
    if nick is None:
        return _fail("Type a first name or a nickname. No email address, link or phone number.")
    u = anvil.users.get_user()
    if u is not None and st["user"] == u:
        return _fail("This is your own studio. Give the link to your students.")
    if u is not None and any(True for _ in app_tables.studio_students.search(user=u)):
        return _fail("Your account is already in a studio. Leave that one first.")
    rows = _students(st)
    if len(rows) >= limits(st["user"])["students"]:
        return _fail("This studio is full. Tell your teacher.")
    names = {(r["nick"] or "").lower() for r in rows}
    if nick.lower() in names:
        return _fail("Somebody in this studio already uses that nickname. Add a letter or a number.")
    token = H.secret()
    t = H.today_of(today)
    r = app_tables.studio_students.add_row(studio=st, nick=nick, token_hash=H.digest(token), user=u, data={}, note="",
                                           homework=None, joined=H.now(), updated=H.now())
    _write(r, progress, t)
    return dict(_mine(r, t), token=token)


def _write(r, progress, today):
    """Refresh what the studio shows: an account's own saved progress, or a guest's from the browser (cleaned as always)."""
    u = anvil.users.get_user()
    if u is not None and u == r["studio"]["user"]:
        return   # the teacher looking at a page on a student's device: their own playing doesn't belong here
    p = G._load(u) if u is not None else G.normalize(progress)
    data = snapshot(p, r["studio"]["user"], G.journey(), today)
    data["ticks"] = _ticks(p, r["homework"]) if r["homework"] else []
    r["data"] = data
    r["updated"] = H.now()


def _mine(r, today):
    owner = r["studio"]["user"]
    return {"ok": True, "studio": r["studio"]["name"], "row": row_view(r, today), "homework": r["homework"],
            "pieces": [_piece_line(x) for x in app_tables.pieces.search(owner=owner) if x["shared"]],
            "diary": _diary(r)}


@anvil.server.callable
@tables.in_transaction
def my_studio(token=None, progress=None, today=None):
    """What the teacher sees about me, after bringing it up to date. gone=True: the teacher or I ended it."""
    r = student_of(token)
    if r is None:
        return _fail(LEFT, gone=True)
    t = H.today_of(today)
    _write(r, progress, t)
    return _mine(r, t)


@anvil.server.callable
@tables.in_transaction
def studio_leave(token=None):
    r = student_of(token)
    if r is None:
        return _fail(LEFT, gone=True)
    _delete_student(r)
    return {"ok": True}


# ---------------------------------------------------------------- the practice diary (recordings a student sends)

def _diary(r):
    cut = H.now() - dt.timedelta(days=DIARY_DAYS)
    out = []
    for d in list(app_tables.studio_diary.search(tables.order_by("created", ascending=False), student=r)):
        if d["created"] < cut:
            d.delete()
            continue
        out.append({"id": d.get_id(), "text": d["text"] or "", "what": d["what"] or "", "kind": d["kind"], "seconds": d["seconds"],
                    "created": d["created"].isoformat()})
    return out


@anvil.server.callable
@tables.in_transaction
def diary_send(token, text, what, kind, ev=None, media=None):
    """One recording for the teacher: notes (tiny and exact) or up to a minute of sound. Never a video."""
    r = student_of(token)
    if r is None:
        return _fail(LEFT, gone=True)
    if H.limited("diary", 20, 3600):
        return _fail("That's a lot of recordings for one hour. Try again later.")
    if len(_diary(r)) >= DIARY_MAX:
        return _fail("Your diary holds %d recordings. Delete an old one first." % DIARY_MAX)
    row: dict = {"student": r, "text": H.text(text, 200), "what": H.text(what, 70), "created": H.now(), "ev": None, "audio": None}
    if kind == "notes":
        row["ev"] = H.clean_events(ev, DIARY_SECONDS * 1000 + 500)
        if row["ev"] is None:
            return _fail("That recording can't be used. Play at least four notes, a minute at most.")
        row.update(kind="notes", seconds=round(row["ev"][-1][0] / 1000.0, 1))
    else:
        got = H.clean_wav(media, DIARY_SECONDS)
        if got is None:
            return _fail("That recording can't be used. Record between 1 and %d seconds." % DIARY_SECONDS)
        row.update(kind="audio", audio=got[0], seconds=got[1])
    app_tables.studio_diary.add_row(**row)
    return {"ok": True, "diary": _diary(r)}


def _diary_row(did, token):
    """A recording for its student or for the teacher of that student; nobody else."""
    d = app_tables.studio_diary.get_by_id(did) if isinstance(did, str) else None
    if d is None:
        return None
    u = anvil.users.get_user()
    if u is not None and d["student"]["studio"]["user"] == u:
        return d
    mine = student_of(token)
    return d if mine is not None and d["student"] == mine else None


@anvil.server.callable
def diary_open(did, token=None):
    d = _diary_row(did, token)
    if d is None:
        return _fail("This recording was deleted.")
    return {"ok": True, "kind": d["kind"], "ev": d["ev"], "audio": d["audio"]}


@anvil.server.callable
@tables.in_transaction
def diary_delete(did, token=None):
    d = _diary_row(did, token)
    if d is None:
        return _fail("This recording was deleted.")
    r = d["student"]
    d.delete()
    return {"ok": True, "diary": _diary(r)}


@anvil.server.callable
def studio_diary(sid):
    r = _own_student(sid)
    return _fail(NO_STUDENT) if r is None else {"ok": True, "diary": _diary(r)}


# ---------------------------------------------------------------- pieces somebody brought (read in the browser, checked here)

MAX_SEQ, MAX_NOTES, MAX_BEATS, MAX_CHORD, MAX_SPAN = 9000, 700, 480, 5, 14


def _line_problem(seq, hand):
    if len(seq) > MAX_SEQ:
        return "The %s hand is too long. Bring a shorter part of the piece." % hand
    parsed = M.parse_seq(seq)
    if parsed is None:
        return "The %s hand has something in it that can't be read." % hand
    ev = [e for e in parsed[0] if e["notes"]]
    if sum(len(e["notes"]) for e in ev) > MAX_NOTES or parsed[1] > MAX_BEATS:
        return "The %s hand is too long: %d notes and %d beats at most." % (hand, MAX_NOTES, MAX_BEATS)
    for e in ev:
        if not 24 <= min(e["notes"]) or max(e["notes"]) > 103:
            return "The %s hand leaves the keyboard this app can show." % hand
        if len(e["notes"]) > MAX_CHORD or max(e["notes"]) - min(e["notes"]) > MAX_SPAN:
            return "The %s hand has a chord one hand can't reach (more than five notes, or wider than a ninth)." % hand
    return ""


def clean_piece(data):
    """(clean piece, problem). Notes are text in the app's own small format, so nothing from the file is ever run."""
    data = data if isinstance(data, dict) else {}
    title = H.text(data.get("title"), 60)
    if len(title) < 2:
        return None, "Give the piece a name."
    r, l = H.text(data.get("r"), MAX_SEQ + 1), H.text(data.get("l"), MAX_SEQ + 1)
    for seq, hand in ((r, "right"), (l, "left")):
        if seq:
            bad = _line_problem(seq, hand)
            if bad:
                return None, bad
    parsed = M.parse_seq(r) if r else None
    if parsed is None or len([1 for e in parsed[0] if e["notes"]]) < 4:
        return None, "The right hand needs at least four notes."
    lp = M.parse_seq(l) if l else None
    if lp is not None and not any(e["notes"] for e in lp[0]):
        l = ""
    return {"title": title, "r": r, "l": l, "bpm": G._int(data.get("bpm"), 30, 220)}, ""


def _piece_line(x):
    d = x["data"]
    n = M.parse_seq(d["r"])
    return {"key": x["key"], "title": d["title"], "hands": 2 if d["l"] else 1, "bpm": d["bpm"], "shared": bool(x["shared"]),
            "seconds": int(round(n[1] * 60.0 / d["bpm"])) if n else 0}


def _my_pieces(u):
    return [_piece_line(x) for x in sorted(app_tables.pieces.search(owner=u), key=lambda r: r["title"].lower())]


def _piece_row(key, token):
    if not isinstance(key, str) or not G.PIECE_RE.match(key):
        return None
    x = app_tables.pieces.get(key=key)
    if x is None:
        return None
    u = anvil.users.get_user()
    if u is not None and x["owner"] == u:
        return x
    r = student_of(token)
    return x if x["shared"] and r is not None and r["studio"]["user"] == x["owner"] else None


def piece_for(key, token):
    """The piece's notes for whoever may play it (the owner, or a student of the owner when it is shared); None otherwise."""
    x = _piece_row(key, token)
    return None if x is None else dict(x["data"])


@anvil.server.callable
def my_pieces():
    u = _user()
    return {"ok": True, "pieces": _my_pieces(u), "limits": limits(u)}


@anvil.server.callable
@tables.in_transaction
def piece_save(key, data, rights, shared):
    u = _user()
    if rights is not True:
        return _fail("Tick the box that says you may use this piece.")
    piece, bad = clean_piece(data)
    if bad:
        return _fail(bad)
    if key:
        x = app_tables.pieces.get(key=str(key))
        if x is None or x["owner"] != u:
            return _fail(NO_PIECE)
        x.update(title=piece["title"], data=piece, shared=bool(shared), rights_at=H.now(), updated=H.now())
    else:
        lim = limits(u)
        if len(app_tables.pieces.search(owner=u)) >= lim["pieces"]:
            return _fail("You have %d of %d pieces." % (lim["pieces"], lim["pieces"]), full=not lim["full"])
        key = H.code8().lower() + H.code8().lower()
        app_tables.pieces.add_row(key=key, owner=u, title=piece["title"], data=piece, shared=bool(shared), rights_at=H.now(),
                                  created=H.now(), updated=H.now())
    return {"ok": True, "key": key, "pieces": _my_pieces(u), "limits": limits(u)}


@anvil.server.callable
@tables.in_transaction
def piece_delete(key):
    u = _user()
    x = app_tables.pieces.get(key=str(key or ""))
    if x is None or x["owner"] != u:
        return _fail(NO_PIECE)
    x.delete()
    return {"ok": True, "pieces": _my_pieces(u), "limits": limits(u)}


@anvil.server.callable
def piece_open(key, token=None):
    """A piece with its levels, for the owner or a student of the owner."""
    x = _piece_row(key, token)
    if x is None:
        return _fail(NO_PIECE)
    u = anvil.users.get_user()
    d = x["data"]
    return {"ok": True, "key": key, "title": d["title"], "seq": d["r"], "left": d["l"], "bpm": d["bpm"], "shared": bool(x["shared"]),
            "mine": u is not None and x["owner"] == u, "split": SG.split_at(d["r"], d["l"]) if d["l"] else 60,
            "modes": {m: G.piece_level(key, d, m) for m in SG.MODES if d["l"] or m in SG.ONE_HAND}}
