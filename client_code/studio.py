"""The studio from the browser's side (server_code/Studio.py decides who may read what).

    token() / joined()       this browser's key to a teacher's studio, or ""; joined() = the studio's name or ""
    sync_soon()              after playing: bring the studio's row up to date, quietly
    sync()                   the same now, with the reply: what the teacher sees (my_studio), or None when it ended
    keep(r) / forget()       after joining / leaving
    piece_name(key), pieces()   the pieces the teacher shares
    is_teacher() / set_teacher(on)   this browser opened a studio (its tab shows in the bar)
A new homework from the studio lands in the same place as a homework link (homework.py), so the checklist, the ticks and the
weekly report work the same way for both.
"""
import anvil.server
from anvil.js import window

from . import dr, game, homework, state

STORE = "dr.studio"          # {"token", "name", "seen": the last homework code taken over}
TEACHER = "dr.studio.teacher"
_s: dict = {"mine": None, "timer": None}


def _kept():
    k = dr.store_get(STORE, None)
    return k if isinstance(k, dict) else {}


def token():
    return str(_kept().get("token") or "")


def joined():
    return str(_kept().get("name") or "")


def is_teacher():
    return bool(dr.store_get(TEACHER, False))


def set_teacher(on):
    if on:
        dr.store_set(TEACHER, True)
    else:
        dr.store_del(TEACHER)


def mine():
    return _s["mine"]


def pieces():
    return (_s["mine"] or {}).get("pieces") or []


def piece_name(key):
    for p in pieces():
        if p["key"] == key:
            return p["title"]
    return ""


def keep(r):
    """Remember the studio and take over a new homework. r = the reply of join() or my_studio()."""
    _s["mine"] = r
    k = _kept()
    if r.get("token"):
        k = {"token": r["token"], "seen": ""}
    k["name"] = r["studio"]
    hw = r.get("homework")
    code = homework.encode({x: hw[x] for x in ("v", "t", "n", "f", "d", "m", "k", "x")}) if hw else ""
    new = bool(code) and code != k.get("seen")
    if new:
        homework.save(code, hw)
        k["seen"] = code
    dr.store_set(STORE, k)
    return new


def forget():
    _s["mine"] = None
    dr.store_del(STORE)


def _args():
    return token() or None, game.S["progress"] if game.S["guest"] else None, dr.today()


def sync(quiet=True):
    if not joined() or not game.ready():
        return None
    try:
        r = anvil.server.call_s("my_studio", *_args()) if quiet else anvil.server.call("my_studio", *_args())
    except Exception as e:
        print("my_studio failed: %r" % (e,))
        return None
    if not r.get("ok"):
        if r.get("gone"):
            name = joined()
            forget()
            state.toast("You're no longer in the studio of %s. Your progress is still yours." % name)
        return None
    if keep(r) and quiet:
        state.toast("📋 New homework from %s" % r["studio"])
        from . import router
        router.refresh_shell()
    return r


def sync_soon():
    if not joined():
        return
    if _s["timer"]:
        window.clearTimeout(_s["timer"])
    _s["timer"] = window.setTimeout(dr.report(lambda *a: sync()), 1500)


def start():
    """Once per visit: is there new homework?"""
    if joined():
        sync_soon()
