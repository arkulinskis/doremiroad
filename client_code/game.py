"""The player's game state in the browser and the lookups every page uses (was the `st` object of the old GamePage).

    game.ready()             the road has been loaded this visit
    game.ensure()            load it if needed (guest progress from this browser, or the account's); False = failed
    game.act(name, *args)    a game action (finish_level, finish_daily, finish_song, buy, equip): guests send their progress along
                             and the guest_* twin runs; returns the reply (with "report") or None after a toast
    game.S                   {me, progress, status, journey, catalog, songs, daily, today, guest, sel}
    game.song(key) / song_level(key, mode) / song_stars(key)    the Song Shelf (levels built by server_code/Songs.py)
    game.log_practice(seconds, kind)   playing time no finished run reported (quiet; weekly report + homework)
    game.rec(key) / unlocked(key) / terr_state(t) / current_terr() / next_level(key) / find_level(key) ...
The server checks every result; this file only mirrors what it sends.
"""
import anvil.server

from . import dr, state

GUEST_KEY = "dr.guest"  # the JavaScript version's browser key: guest progress carries over
S: dict = {"me": None, "progress": None, "status": None, "journey": [], "catalog": None, "daily": None, "today": "",
     "guest": True, "sel": None, "loaded": False, "songs": {"shelves": [], "songs": []}}
SONG_MODES = ("learn", "practice", "perform", "right", "left", "both")
SONG_MODE_NAMES = {"learn": "Learn", "practice": "Practice", "perform": "Perform", "right": "Right hand",
                   "left": "Left hand", "both": "Both hands"}
SONG_MODE_ICONS = {"learn": "🐢", "practice": "🎯", "perform": "⭐", "right": "👉", "left": "👈", "both": "👐"}
SONG_MODE_SUBS = {"learn": "note by note", "practice": "70% speed", "perform": "full speed", "right": "the app plays the left",
                  "left": "the app plays the tune", "both": "70% speed"}
PIECES: dict = {}   # own pieces opened this visit: {key: the server's piece_open()}
C: dict = {"codex": {}, "composers": {}, "badges": {}, "shop": {}}


def ready():
    return bool(S["loaded"])


def reset():
    S.update({"loaded": False, "me": None, "progress": None, "status": None, "sel": None})


def _set_catalog(c):
    S["catalog"] = c
    C["codex"] = {x["key"]: x for x in c["codex"]}
    C["composers"] = {x["key"]: x for x in c["composers"]}
    C["badges"] = {x["key"]: x for x in c["badges"]}
    C["shop"] = {k: {x["key"]: x for x in v} for k, v in c["shop"].items()}


def apply(r):
    if not r or not r.get("ok"):
        return r
    if r.get("catalog"):
        _set_catalog(r["catalog"])
    if r.get("journey") is not None:
        S["journey"] = r["journey"]
    if r.get("songs") is not None:
        S["songs"] = r["songs"]
    for k in ("me", "progress", "status", "daily", "today"):
        if k in r and r[k] is not None:
            S[k] = r[k]
    if S["guest"]:
        dr.store_set(GUEST_KEY, S["progress"])
    S["loaded"] = True
    return r


def _call(fn, *args):
    try:
        return anvil.server.call(fn, *args)
    except anvil.server.AppOfflineError:
        return {"ok": False, "error": "You seem to be offline. Check your connection and try again."}
    except Exception as e:
        name = type(e).__name__
        if name == "SessionExpiredError":
            return {"ok": False, "error": "Your session expired. Reload the page and sign in again."}
        if name == "PermissionDenied":
            return {"ok": False, "error": str(e) or "Please sign in."}
        print("server call %s failed: %r" % (fn, e))
        return {"ok": False, "error": "Something went wrong on the road. Please try again."}


def load():
    S["guest"] = state.me() is None
    if S["guest"]:
        r = _call("guest_state", dr.store_get(GUEST_KEY, None), dr.today())
    else:
        r = _call("get_state", dr.today())
    if not r or not r.get("ok"):
        state.toast((r or {}).get("error") or "Could not load the road.", "error")
        return None
    apply(r)
    from . import studio
    studio.start()
    return r


def ensure():
    """Load the road once per visit (and again after signing in or out)."""
    if S["loaded"] and S["guest"] == (state.me() is None):
        return True
    return load() is not None


def act(name, *args):
    if S["guest"]:
        r = _call("guest_" + name, S["progress"], *args, dr.today())
    else:
        r = _call(name, *args, dr.today())
    if not r or not r.get("ok"):
        state.toast((r or {}).get("error") or "Something went wrong.", "error")
        return None
    apply(r)
    if name.startswith("finish"):
        _tell_studio()
    return r


def signed_in():
    """After signing in or up: bring the guest's browser progress along (once), then load the account's road."""
    S["guest"] = False
    g = dr.store_get(GUEST_KEY, None)
    r = _call("import_guest", g, dr.today()) if g else _call("get_state", dr.today())
    if not r or not r.get("ok"):
        state.toast((r or {}).get("error") or "Could not load your progress.", "error")
        S["loaded"] = False
        return False
    apply(r)
    if g:
        dr.store_del(GUEST_KEY)
    return True


def log_practice(seconds, kind="run", where=None, bars=None):
    """Playing time that no finished run reported (a failed or quit run, a Practice Room session). Quiet: no spinner,
    no message if it fails (it's only the practice log)."""
    if not S["loaded"] or seconds < (10 if kind == "run" else 30):
        return
    try:
        if S["guest"]:
            r = anvil.server.call_s("guest_log_practice", S["progress"], int(seconds), kind, dr.today(), where, bars)
        else:
            r = anvil.server.call_s("log_practice", int(seconds), kind, dr.today(), where, bars)
    except Exception as e:
        print("log_practice failed: %r" % e)
        return
    apply(r)
    _tell_studio()


def _tell_studio():
    """If this browser is in a teacher's studio, the studio gets the new state (quietly, a moment later)."""
    from . import studio
    studio.sync_soon()


def hard_bars(least=2):
    """Bars to work on, hardest first: [{"w": where, "b": "r5", "miss": 3, "of": 5}] (the server keeps the last five tries)."""
    out = []
    for i, (w, bars) in enumerate((S["progress"].get("hard") or {}).items()):
        for b, t in bars.items():
            if t.count("1") >= least:
                out.append({"w": w, "b": b, "miss": t.count("1"), "of": len(t), "i": i})
    out.sort(key=lambda x: (-x["miss"], -x["i"], x["b"]))
    return out


def piece(key):
    """An own piece, from the server once per visit. None when it can't be opened here."""
    if key not in PIECES:
        from . import studio
        r = _call("piece_open", key, studio.token())
        if not r or not r.get("ok"):
            return None
        PIECES[key] = r
    return PIECES[key]


def piece_title(key):
    from . import studio
    return (PIECES.get(key) or {}).get("title") or studio.piece_name(key) or "A piece of your own"


def piece_stars(key):
    r = (S["progress"].get("pieces") or {}).get(key) or {}
    return {m: int(r.get(m) or 0) for m in SONG_MODES}


def loop_source(where, bar):
    """What the loop needs to know about a hard bar: {title, seq, bpm, left} or None. seq = the hand that is practised."""
    hand, n = bar[:1], bar[1:]
    if hand not in ("r", "l") or not n.isdigit():
        return None
    if where.startswith("l."):
        key, _dot, i = where[2:].rpartition(".")
        x = find_level(key)
        steps = (x["l"]["data"].get("steps") or []) if x else []
        st = steps[int(i)] if i.isdigit() and int(i) < len(steps) else None
        if x is None or st is None or st.get("t") != "rush":
            return None
        src = {"title": x["l"]["name"], "seq": st.get("seq"), "bpm": float(st.get("bpm") or 90)}
    else:
        s = piece(where[2:]) if where.startswith("p.") else song(where)
        if s is None:
            return None
        src = {"title": s["title"], "seq": s["left"] if hand == "l" else s["seq"], "bpm": float(s["bpm"])}
    cut = dr.slice_bar(src["seq"], int(n))
    return dict(src, cut=cut) if cut else None


def rename(name):
    r = _call("set_name", name, dr.today())
    if not r or not r.get("ok"):
        state.toast((r or {}).get("error") or "Could not rename.", "error")
        return False
    apply(r)
    return True


def leaderboard(key):
    try:
        return anvil.server.call_s("leaderboard", key)
    except Exception as e:
        print("leaderboard failed: %r" % (e,))
        return {"error": "Could not load the scores right now."}


# ---------------------------------------------------------------- lookups
def rec(key):
    return (S["progress"].get("levels") or {}).get(key) or {"stars": 0, "best": 0, "score": 0, "clears": 0}


def unlocked(key):
    return key in S["status"]["unlocked"]


def all_levels():
    return [{"t": t, "l": l, "i": i} for t in S["journey"] for i, l in enumerate(t["levels"])]


def find_level(key):
    for x in all_levels():
        if x["l"]["key"] == key:
            return x
    return None


def find_terr(key):
    for t in S["journey"]:
        if t["key"] == key:
            return t
    return None


def terr_state(t):
    st = S["status"]
    if t["key"] in st["mastered"]:
        return "mastered"
    if t["key"] in st["conquered"]:
        return "conquered"
    return "open" if any(unlocked(l["key"]) for l in t["levels"]) else "locked"


def current_terr():
    for t in S["journey"]:
        if any(unlocked(l["key"]) and not rec(l["key"])["stars"] for l in t["levels"]):
            return t
    opened = [t for t in S["journey"] if terr_state(t) != "locked"]
    return opened[-1] if opened else (S["journey"][0] if S["journey"] else None)


def next_level(key):
    al = all_levels()
    idx = next((i for i, x in enumerate(al) if x["l"]["key"] == key), -1)
    for x in al[idx + 1:]:
        if unlocked(x["l"]["key"]):
            return x
    return None


def codex_where():
    w = {}
    for x in all_levels():
        for k in x["l"]["data"].get("codex") or []:
            w.setdefault(k, x)
    return w


def card_where():
    w = {}
    for x in all_levels():
        cards = x["l"]["data"].get("cards") or {}
        for how in ("clear", "three"):
            k = cards.get(how)
            if k and k not in w:
                w[k] = {"x": x, "how": how}
    return w


def banner_colour():
    b = C["shop"].get("banners", {}).get(S["progress"]["equip"].get("banners"))
    return b["color"] if b else "#c8434e"


def stars_text(n, total=3):
    return "★" * int(n) + "☆" * (total - int(n))


def can_buy_any():
    p = S["progress"]
    for kind, items in S["catalog"]["shop"].items():
        for x in items:
            if 0 < x["price"] <= p["ducats"] and x["key"] not in p["owned"][kind]:
                return True
    return False


def step_icons(data):
    out = []
    for s in data.get("steps") or []:
        ic = dr.step_icon(s.get("t"))
        if ic and ic not in out:
            out.append(ic)
    return " ".join(out)


# ---------------------------------------------------------------- the Song Shelf
def song(key):
    for s in S["songs"]["songs"]:
        if s["key"] == key:
            return s
    return None


def song_level(key, mode):
    s = song(key)
    return s["modes"].get(mode) if s else None


def song_stars(key):
    rec = (S["progress"].get("songs") or {}).get(key) or {}
    return {m: int(rec.get(m) or 0) for m in SONG_MODES}


def songs_performed():
    return [k for k, v in (S["progress"].get("songs") or {}).items() if (v or {}).get("perform")]


def rank_line():
    r = S["status"]["rank"]
    if r.get("next"):
        return "%s / %s XP" % (dr.fmt(r["xp"]), dr.fmt(r["next"]))
    return "%s XP" % dr.fmt(r["xp"])


def rank_pct():
    r = S["status"]["rank"]
    if not r.get("next"):
        return 100
    return int(round(100.0 * (r["xp"] - r["from"]) / max(1, r["next"] - r["from"])))
