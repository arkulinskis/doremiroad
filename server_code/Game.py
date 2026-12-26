# Game — Server Module. Everything a player does: load the road, finish levels, daily practice, shop.
#
# Progress is one Simple Object per player (users.progress). Guests keep the same object in their
# browser and send it with each call (the guest_* functions), so every rule lives here once:
# the apply_* functions take a progress dict and return a new one plus a report for the results screen.
import datetime as dt
import random
import re

import anvil.server
import anvil.tables as tables
import anvil.users
from anvil.tables import app_tables

from . import Catalog as C
from . import Levels as L
from . import Songs as SG
from . import AdminAccess

# Accounts with these emails become admins the first time they sign in (users.is_admin can also be ticked by hand).
ADMIN_EMAILS = AdminAccess.ADMIN_EMAILS  # from the App Secret `admin_emails`

STAT_KEYS = ("notes", "chords", "ear", "quiz", "perfects", "runs", "flawless", "max_combo", "midi_runs", "dailies",
             "xp_earned", "ducats_earned")

# The practice log (progress["log"]): {"YYYY-MM-DD": {"s": seconds played, "r": runs, "c": [up to 12 things cleared]}}
# for the weekly report and the homework checklist. Cleared keys: "l:<level>", "d" (daily), "s:<song>:<mode>".
LOG_DAYS = 60            # newest days kept
LOG_DAY_CAP = 4 * 3600   # seconds counted per day
LOG_RUN_CAP = 1200       # seconds one finished run can add
LOG_CALL_CAP = 1800      # seconds one log_practice call can add
LOG_KEYS_PER_DAY = 12
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Hard bars (progress["hard"]): {"<where>": {"r5": "10110"}}. <where> is a song key, "p.<piece key>" or "l.<level key>.<step>";
# r5 = right hand, bar 5 (l5 = left hand); the text is the last five tries, newest last, 1 = at least one note missed.
# A bar leaves the list once its last five tries were clean, or when the loop was finished at full speed.
HARD_WHERE = re.compile(r"^([a-z0-9-]{1,60}|p\.[a-z0-9]{6,20}|l\.[a-z0-9-]{1,60}\.\d{1,2})$")
HARD_BAR = re.compile(r"^[rl]\d{1,3}$")
HARD_TRIES = 5
HARD_MAX = (30, 40)      # places kept, bars kept per place
PIECE_RE = re.compile(r"^[a-z0-9]{6,20}$")
PIECES_MAX = 80


def _now():
    return dt.datetime.now(dt.timezone.utc)


def _iso(d):
    return d.isoformat() if d else None


def _client_today(today):
    """The player's local date, accepted only within a day of UTC (it drives the daily practice)."""
    utc = _now().date()
    try:
        d = dt.date.fromisoformat(str(today)[:10])
        if abs((d - utc).days) <= 1:
            return d
    except Exception:
        pass
    return utc


# ---------------------------------------------------------------- seeding and the road

def ensure_seeded():
    if len(app_tables.territories.search()) == 0:
        seed_defaults()


def seed_defaults():
    """Add the built-in territories and levels that aren't in the tables yet. Returns how many were added."""
    added = 0
    have_t: dict = {r["key"]: r for r in app_tables.territories.search()}
    for i, t in enumerate(L.TERRITORIES):
        if t["key"] not in have_t:
            have_t[t["key"]] = app_tables.territories.add_row(
                key=t["key"], name=t["name"], emoji=t["emoji"], blurb=t["blurb"], color=t["color"],
                x=float(t["x"]), y=float(t["y"]), position=float(i), published=True)
            added += 1
    have_l = {r["key"] for r in app_tables.levels.search()}
    pos = {}
    for lv in L.LEVELS:
        pos[lv["territory"]] = pos.get(lv["territory"], -1) + 1
        if lv["key"] not in have_l:
            app_tables.levels.add_row(key=lv["key"], territory=have_t[lv["territory"]], name=lv["name"],
                                      position=float(pos[lv["territory"]]), data=lv["data"], published=True,
                                      updated=_now(), builtin=True, clears=0)
            added += 1
    return added


def journey(include_unpublished=False):
    """Territories in order, each with its levels in order (published only, unless asked)."""
    out = []
    levels = {}
    for lv in app_tables.levels.search():
        if (lv["published"] or include_unpublished) and lv["territory"] is not None:
            levels.setdefault(lv["territory"]["key"], []).append(lv)
    for t in sorted(app_tables.territories.search(), key=lambda r: (r["position"] or 0, r["name"] or "")):
        if not (t["published"] or include_unpublished):
            continue
        rows = sorted(levels.get(t["key"], []), key=lambda r: (r["position"] or 0, r["name"] or ""))
        out.append({"key": t["key"], "name": t["name"], "emoji": t["emoji"] or "\U0001F3B5", "blurb": t["blurb"] or "",
                    "color": t["color"] or "#8b93b8", "x": t["x"] if t["x"] is not None else 50,
                    "y": t["y"] if t["y"] is not None else 50, "published": bool(t["published"]),
                    "levels": [{"key": r["key"], "name": r["name"], "data": r["data"], "published": bool(r["published"]),
                                "builtin": bool(r["builtin"]), "clears": r["clears"] or 0, "_row": r} for r in rows]})
    return out


def _public_journey(jr):
    return [{k: t[k] for k in ("key", "name", "emoji", "blurb", "color", "x", "y")} |
            {"levels": [{"key": l["key"], "name": l["name"], "data": l["data"]} for l in t["levels"]]}
            for t in jr]


# ---------------------------------------------------------------- progress

def new_progress():
    return {"v": 1, "xp": 0, "ducats": 0, "levels": {}, "codex": [], "cards": {}, "badges": {},
            "stats": {k: 0 for k in STAT_KEYS}, "daily": {"last": None, "streak": 0, "best": 0},
            "owned": {kind: [C.DEFAULTS[kind]] for kind in C.SHOP}, "equip": dict(C.DEFAULTS), "songs": {}, "log": {},
            "pieces": {}, "hard": {}}


def _int(v, lo=0, hi=10 ** 7):
    try:
        v = int(v)
    except Exception:
        return lo
    return max(lo, min(hi, v))


def _num(v, lo, hi):
    try:
        v = float(v)
    except Exception:
        return lo
    if v != v:  # NaN
        return lo
    return max(lo, min(hi, v))


def normalize(p):
    """A clean copy of a progress dict: known keys only, sane numbers (guests send theirs from the browser)."""
    base = new_progress()
    if not isinstance(p, dict):
        return base
    base["xp"] = _int(p.get("xp"), 0, 10 ** 7)
    base["ducats"] = _int(p.get("ducats"), 0, 10 ** 6)
    for k, v in (p.get("levels") or {}).items():
        if isinstance(v, dict) and isinstance(k, str) and len(k) < 80:
            base["levels"][k] = {"stars": _int(v.get("stars"), 0, 3), "best": _num(v.get("best"), 0, 100),
                                 "score": _int(v.get("score"), 0, 10 ** 7), "clears": _int(v.get("clears"), 0, 10 ** 5),
                                 "c1": bool(v.get("c1")), "c3": bool(v.get("c3"))}
    base["codex"] = [k for k in dict.fromkeys(p.get("codex") or []) if k in C.CODEX_BY_KEY]
    for k, v in (p.get("cards") or {}).items():
        if k in C.COMPOSER_BY_KEY and _int(v) > 0:
            base["cards"][k] = _int(v, 0, 999)
    for k, v in (p.get("badges") or {}).items():
        if k in C.BADGE_KEYS:
            base["badges"][k] = str(v)[:10]
    for k in STAT_KEYS:
        base["stats"][k] = _int((p.get("stats") or {}).get(k), 0, 10 ** 7)
    d = p.get("daily") or {}
    base["daily"] = {"last": str(d.get("last"))[:10] if d.get("last") else None,
                     "streak": _int(d.get("streak"), 0, 10 ** 4), "best": _int(d.get("best"), 0, 10 ** 4)}
    owned = p.get("owned") or {}
    for kind in C.SHOP:
        keys = [x for x in (owned.get(kind) or []) if x in C.SHOP_BY_KEY[kind]]
        base["owned"][kind] = [C.DEFAULTS[kind]] + [x for x in dict.fromkeys(keys) if x != C.DEFAULTS[kind]]
        e = (p.get("equip") or {}).get(kind)
        base["equip"][kind] = e if e in base["owned"][kind] else C.DEFAULTS[kind]
    songs = p.get("songs") if isinstance(p.get("songs"), dict) else {}
    for k, v in songs.items():
        if k in SG.SONG_BY_KEY and isinstance(v, dict):
            rec = {m: _int(v.get(m), 0, 3) for m in SG.MODES if _int(v.get(m), 0, 3) > 0}
            if rec:
                base["songs"][k] = rec
    pieces = p.get("pieces") if isinstance(p.get("pieces"), dict) else {}
    for k, v in list(pieces.items())[-PIECES_MAX:]:
        if isinstance(k, str) and PIECE_RE.match(k) and isinstance(v, dict):
            stars = {m: _int(v.get(m), 0, 3) for m in SG.MODES if _int(v.get(m), 0, 3) > 0}
            if stars:
                base["pieces"][k] = stars
    base["hard"] = _clean_hard(p.get("hard"))
    base["log"] = _clean_log(p.get("log"))
    return base


def _clean_hard(hard):
    """Only well-formed places and bars; bars whose kept tries were all clean are dropped."""
    out = {}
    for k, v in list((hard if isinstance(hard, dict) else {}).items())[-HARD_MAX[0]:]:
        if not (isinstance(k, str) and HARD_WHERE.match(k) and isinstance(v, dict)):
            continue
        bars = {}
        for b, tries in list(v.items())[-HARD_MAX[1]:]:
            if isinstance(b, str) and HARD_BAR.match(b) and isinstance(tries, str):
                t = "".join(c for c in tries if c in "01")[-HARD_TRIES:]
                if "1" in t:
                    bars[b] = t
        if bars:
            out[k] = bars
    return out


def note_bars(p, where, bars):
    """Add one run's bars to the hard-bar memory. bars comes from the browser: {"<step>.<hand><bar>": 1 missed / 0 clean}.
    where(step) names the place. A bar that was never missed isn't stored."""
    got = {}
    for k, v in list((bars if isinstance(bars, dict) else {}).items())[:400]:
        step, _dot, bar = str(k).partition(".")
        if step.isdigit() and HARD_BAR.match(bar):
            w = where(int(step))
            if w and HARD_WHERE.match(w):
                spot = got.setdefault(w, {})
                spot[bar] = max(spot.get(bar, 0), 1 if v else 0)
    for w, bs in got.items():
        old = p["hard"].pop(w, {})   # popped and put back last: the newest places are the ones kept
        for b, miss in bs.items():
            if miss or b in old:
                old[b] = (old.get(b, "") + str(miss))[-HARD_TRIES:]
        if old:
            p["hard"][w] = old
    p["hard"] = _clean_hard(p["hard"])


def hard_bars(p, least=2):
    """The bars to work on, hardest first: [{"w", "b", "miss", "of"}] (missed `miss` times in the last `of` tries)."""
    out = []
    for i, (w, bars) in enumerate(p["hard"].items()):
        for b, t in bars.items():
            if t.count("1") >= least:
                out.append({"w": w, "b": b, "miss": t.count("1"), "of": len(t), "_i": i})
    out.sort(key=lambda x: (-x["miss"], -x["_i"], x["b"]))
    for x in out:
        x.pop("_i")
    return out


def _level_place(key):
    return lambda step: "l.%s.%d" % (key, step)


def _valid_day(k):
    if not (isinstance(k, str) and DATE_RE.match(k)):
        return False
    try:
        dt.date(int(k[:4]), int(k[5:7]), int(k[8:10]))
        return True
    except Exception:
        return False


def _clean_log(log):
    """Only real dates, capped numbers, short key lists; the newest LOG_DAYS days."""
    log = log if isinstance(log, dict) else {}
    out = {}
    for k in sorted([k for k in log if _valid_day(k) and isinstance(log[k], dict)], reverse=True)[:LOG_DAYS]:
        v = log[k]
        keys = v.get("c") if isinstance(v.get("c"), list) else []
        keys = [x for x in dict.fromkeys(keys) if isinstance(x, str) and 0 < len(x) <= 80][:LOG_KEYS_PER_DAY]
        out[k] = {"s": _int(v.get("s"), 0, LOG_DAY_CAP), "r": _int(v.get("r"), 0, 500), "c": keys}
    return out


def _log(p, today, seconds, run=True, key=None):
    """Add playing time (and a run, and what was cleared) to today's line of the practice log."""
    d = today.isoformat()
    day: dict = p["log"].get(d) or {"s": 0, "r": 0, "c": []}
    day["s"] = min(LOG_DAY_CAP, day["s"] + int(round(max(0.0, float(seconds)))))
    if run:
        day["r"] = min(500, day["r"] + 1)
    if key and key not in day["c"] and len(day["c"]) < LOG_KEYS_PER_DAY:
        day["c"].append(key)
    p["log"][d] = day
    p["log"] = _clean_log(p["log"])


def rank_of(xp):
    idx = 0
    for i, (need, _) in enumerate(C.RANKS):
        if xp >= need:
            idx = i
    nxt = C.RANKS[idx + 1][0] if idx + 1 < len(C.RANKS) else None
    return {"idx": idx, "name": C.RANKS[idx][1], "xp": xp, "from": C.RANKS[idx][0], "next": nxt}


def status(p, jr):
    """What's unlocked, cleared and conquered, plus totals the screens show."""
    unlocked, conquered, mastered, cleared = [], [], [], []
    prev_conquered = True
    for t in jr:
        keys = [l["key"] for l in t["levels"]]
        done = [k for k in keys if p["levels"].get(k, {}).get("stars", 0) >= 1]
        cleared += done
        if prev_conquered:
            for i, k in enumerate(keys):
                if i == 0 or keys[i - 1] in done:
                    unlocked.append(k)
        t_conq = prev_conquered and bool(keys) and len(done) == len(keys)
        if t_conq:
            conquered.append(t["key"])
            if all(p["levels"].get(k, {}).get("stars", 0) >= 3 for k in keys):
                mastered.append(t["key"])
        prev_conquered = t_conq or not keys and prev_conquered
    all_keys = [l["key"] for t in jr for l in t["levels"]]
    return {
        "unlocked": unlocked, "cleared": cleared, "conquered": conquered, "mastered": mastered,
        "stars": sum(p["levels"].get(k, {}).get("stars", 0) for k in all_keys), "stars_max": 3 * len(all_keys),
        "levels_max": len(all_keys), "territories_max": len([t for t in jr if t["levels"]]),
        "codex": len(p["codex"]), "codex_max": len(C.CODEX), "cards": len(p["cards"]), "cards_max": len(C.COMPOSERS),
        "rank": rank_of(p["xp"]),
    }


def check_badges(p, jr, today):
    st = status(p, jr)
    have = p["badges"]
    performed = [k for k, v in p["songs"].items() if k in SG.SONG_BY_KEY and v.get("perform", 0) >= 1]
    tests = {
        "first_note": len(st["cleared"]) >= 1,
        "road_10": len(st["cleared"]) >= 10,
        "road_25": len(st["cleared"]) >= 25,
        "road_all": st["levels_max"] > 0 and len(st["cleared"]) >= st["levels_max"],
        "stars_30": st["stars"] >= 30,
        "stars_75": st["stars"] >= 75,
        "first_flag": len(st["conquered"]) >= 1,
        "flags_5": len(st["conquered"]) >= 5,
        "flags_all": st["territories_max"] > 0 and len(st["conquered"]) >= st["territories_max"],
        "mastery": len(st["mastered"]) >= 1,
        "codex_10": len(p["codex"]) >= 10,
        "codex_all": len(p["codex"]) >= len(C.CODEX),
        "cards_5": len(p["cards"]) >= 5,
        "cards_all": len(p["cards"]) >= len(C.COMPOSERS),
        "daily_3": p["daily"]["best"] >= 3,
        "daily_7": p["daily"]["best"] >= 7,
        "daily_30": p["daily"]["best"] >= 30,
        "stylist": any(len(v) > 1 for v in p["owned"].values()),
        "virtuoso": st["rank"]["idx"] >= 6,
        "caroler": len([k for k in performed if SG.SONG_BY_KEY[k]["shelf"] == "christmas"]) >= 3,
        "songbook": len(performed) >= 10,
    }
    new = []
    for b in C.BADGES:
        if b["key"] in have:
            continue
        ok = p["stats"].get(b["stat"], 0) >= b["at"] if "stat" in b else tests.get(b["key"])
        if ok:
            have[b["key"]] = today.isoformat()
            new.append(b["key"])
    return new


def view(p, jr, today, me, full=True):
    """What the client needs. Actions send full=False: the road and catalog don't change."""
    st = status(p, jr)
    dl = L.daily(today, L.daily_tier(len(st["conquered"])))
    out = {"me": me, "progress": p, "status": st, "today": today.isoformat(),
           "daily": {"level": dl, "done": p["daily"]["last"] == today.isoformat(), "streak": p["daily"]["streak"]}}
    if full:
        out.update(journey=_public_journey(jr), catalog=C.public(), songs=SG.public())
    return out


# ---------------------------------------------------------------- the rules

class GameError(Exception):
    pass


def _score_run(data, result):
    """Check a run's result against what the level holds. Returns (accuracy %, clean numbers)."""
    tot = L.totals(data)
    result = result if isinstance(result, dict) else {}
    if _int(result.get("items"), -1, 10 ** 6) != tot["items"]:
        raise GameError("This level was changed while you played. Reload the page and try again.")
    items = tot["items"]
    hits = _num(result.get("hits"), 0, items)
    acc = 100.0 if items == 0 else round(100.0 * hits / items, 1)
    clean = {
        "items": items, "hits": hits, "accuracy": acc,
        "score": _int(result.get("score"), 0, items * 150 + 100),
        "combo": _int(result.get("combo"), 0, tot["rush"]),
        "perfects": _int(result.get("perfects"), 0, tot["rush"]),
        "notes": _int(result.get("notes"), 0, tot["notes"] + tot["rush_notes"]),
        "chords": _int(result.get("chords"), 0, tot["chords"] + tot["rush_chords"]),
        "ear": _int(result.get("ear"), 0, tot["ear"]),
        "quiz": _int(result.get("quiz"), 0, tot["quiz"]),
        "time": _num(result.get("time"), 1, 24 * 3600),
        "midi": bool(result.get("midi")),
        # Slow it down: rush steps played at 50-100% of their tempo (the item count doesn't change)
        "speed": round(_num(result.get("speed") if result.get("speed") is not None else 1, 0.5, 1), 2),
    }
    return acc, clean


def _stars(data, acc):
    two = _int(data.get("two"), 0, 100) if data.get("two") is not None else L.DEFAULT_TWO
    three = _int(data.get("three"), 0, 100) if data.get("three") is not None else L.DEFAULT_THREE
    return 1 + (acc >= two) + (acc >= three)


def _add_stats(p, clean):
    s = p["stats"]
    for k in ("notes", "chords", "ear", "quiz", "perfects"):
        s[k] += clean[k]
    s["runs"] += 1
    s["max_combo"] = max(s["max_combo"], clean["combo"])
    if clean["items"] and clean["accuracy"] >= 100:
        s["flawless"] += 1
    if clean["midi"]:
        s["midi_runs"] += 1


def _give_card(p, key, report):
    """Add a composer card. A duplicate is sold for ducats instead."""
    if not key or key not in C.COMPOSER_BY_KEY:
        return
    if p["cards"].get(key):
        coins = C.RARITY[C.COMPOSER_BY_KEY[key]["rarity"]]["dupe"]
        p["cards"][key] += 1
        p["ducats"] += coins
        report.setdefault("dupes", []).append({"card": key, "ducats": coins})
    else:
        p["cards"][key] = 1
        report.setdefault("cards", []).append(key)


def apply_finish(p, lv, jr, result, today):
    """Score a cleared level. `result` comes from the browser, so it is checked against what the level holds."""
    key = lv["key"]
    before = status(p, jr)
    if key not in before["unlocked"]:
        raise GameError("That level isn't unlocked yet.")
    data = lv["data"] or {}
    acc, clean = _score_run(data, result)
    need = _int(data.get("pass"), 0, 100) if data.get("pass") is not None else L.DEFAULT_PASS
    if acc < need:
        raise GameError("You need %d%% accuracy to clear this level." % need)
    slow = clean["speed"] < 1
    stars = min(1, _stars(data, acc)) if slow else _stars(data, acc)  # a slowed run clears with one star at most
    rec = p["levels"].get(key) or {"stars": 0, "best": 0.0, "score": 0, "clears": 0, "c1": False, "c3": False}
    first_clear = rec["stars"] == 0
    new_stars = max(0, stars - rec["stars"])
    new_best = acc > rec["best"] and not slow
    new_hi = clean["score"] > rec["score"] and not slow
    rec.update(stars=max(rec["stars"], stars), clears=rec["clears"] + 1)
    if not slow:  # best accuracy and high score only count at full speed
        rec.update(best=max(rec["best"], acc), score=max(rec["score"], clean["score"]))
    report = {"level": key, "accuracy": acc, "stars": stars, "new_stars": new_stars, "first_clear": first_clear,
              "best": rec["best"], "new_best": new_best and not first_clear, "score": clean["score"],
              "high_score": rec["score"], "new_high": new_hi and not first_clear, "combo": clean["combo"],
              "slow": slow, "speed": clean["speed"]}
    # Cards: once per level each.
    cards = data.get("cards") or {}
    if cards.get("clear") and not rec["c1"]:
        rec["c1"] = True
        _give_card(p, cards["clear"], report)
    if cards.get("three") and stars >= 3 and not rec["c3"]:
        rec["c3"] = True
        _give_card(p, cards["three"], report)
    p["levels"][key] = rec
    # Codex pages.
    new_codex = [k for k in data.get("codex") or [] if k in C.CODEX_BY_KEY and k not in p["codex"]]
    p["codex"] += new_codex
    # XP and ducats.
    R: dict = C.REWARDS
    xp_parts, d_parts = [], []
    if first_clear:
        xp_parts.append(("First clear", R["xp_first"] + R["xp_per_item"] * clean["items"]))
        d_parts.append(("First clear", R["ducats_first"]))
    else:
        xp_parts.append(("Practice", R["xp_replay"] + clean["items"] // 2))
        d_parts.append(("Practice", R["ducats_replay"] + R["ducats_replay_star"] * stars))
    if new_stars:
        xp_parts.append(("New stars", R["xp_star"] * new_stars))
        d_parts.append(("New stars", R["ducats_star"] * new_stars))
    xp = sum(v for _, v in xp_parts)
    ducats = sum(v for _, v in d_parts)
    p["xp"] += xp
    p["ducats"] += ducats
    p["stats"]["xp_earned"] += xp
    p["stats"]["ducats_earned"] += ducats
    _add_stats(p, clean)
    _log(p, today, min(clean["time"], LOG_RUN_CAP), True, "l:" + key)
    note_bars(p, _level_place(key), result.get("bars"))
    after = status(p, jr)
    terr = next((t for t in jr if any(l["key"] == key for l in t["levels"])), None)
    report.update(
        xp=xp, ducats=ducats, xp_parts=[list(x) for x in xp_parts], ducat_parts=[list(x) for x in d_parts],
        codex=new_codex, unlocked=[k for k in after["unlocked"] if k not in before["unlocked"]],
        territory=terr["key"] if terr else None,
        conquered=terr["key"] if terr and terr["key"] in after["conquered"] and terr["key"] not in before["conquered"] else None,
        mastered=terr["key"] if terr and terr["key"] in after["mastered"] and terr["key"] not in before["mastered"] else None,
        rank_up=after["rank"]["name"] if after["rank"]["idx"] > before["rank"]["idx"] else None,
        new_badges=check_badges(p, jr, today))
    return p, report


def apply_daily(p, jr, today, result):
    """Daily practice: rewards once a day, a streak for consecutive days and a chance of a composer card."""
    st = status(p, jr)
    dl = L.daily(today, L.daily_tier(len(st["conquered"])))
    acc, clean = _score_run(dl["data"], result)
    if acc < dl["data"]["pass"]:
        raise GameError("You need %d%% accuracy to complete the daily practice." % dl["data"]["pass"])
    _add_stats(p, clean)
    _log(p, today, min(clean["time"], LOG_RUN_CAP), True, "d")
    d = p["daily"]
    report = {"daily": True, "accuracy": acc, "stars": _stars(dl["data"], acc), "score": clean["score"],
              "combo": clean["combo"], "xp": 0, "ducats": 0, "xp_parts": [], "ducat_parts": [], "codex": [],
              "unlocked": [], "conquered": None, "mastered": None, "rank_up": None}
    if d["last"] == today.isoformat():
        report["repeat"] = True
        report["new_badges"] = check_badges(p, jr, today)
        return p, report
    yesterday = (today - dt.timedelta(days=1)).isoformat()
    d["streak"] = d["streak"] + 1 if d["last"] == yesterday else 1
    d["best"] = max(d["best"], d["streak"])
    d["last"] = today.isoformat()
    R: dict = C.REWARDS
    ducats = R["daily_ducats"] + R["daily_streak_bonus"] * (min(d["streak"], R["daily_streak_cap"]) - 1)
    xp = R["xp_daily"]
    p["ducats"] += ducats
    p["xp"] += xp
    p["stats"]["dailies"] += 1
    p["stats"]["xp_earned"] += xp
    p["stats"]["ducats_earned"] += ducats
    report.update(xp=xp, ducats=ducats, streak=d["streak"], xp_parts=[["Daily practice", xp]],
                  ducat_parts=[["Daily practice", R["daily_ducats"]]] +
                  ([["Streak bonus", ducats - R["daily_ducats"]]] if ducats > R["daily_ducats"] else []))
    pool = [c["key"] for c in C.COMPOSERS if c["rarity"] in ("common", "rare") and not p["cards"].get(c["key"])]
    if pool and random.random() < R["daily_card_chance"]:
        _give_card(p, random.choice(pool), report)
    rank_before = rank_of(p["xp"] - xp)["idx"]
    if rank_of(p["xp"])["idx"] > rank_before:
        report["rank_up"] = rank_of(p["xp"])["name"]
    report["new_badges"] = check_badges(p, jr, today)
    return p, report


def apply_song(p, key, mode, jr, result, today):
    """A Song Shelf run (learn, practice, perform, or one hand / both hands). Stars per mode; the first clear of a mode pays
    song_xp and song_ducats, a replay pays the practice reward. No leaderboard."""
    lv = SG.level(key, mode)
    if lv is None:
        raise GameError("That song isn't on the shelf.")
    return _apply_tune(p, "songs", key, mode, lv, jr, result, today)


def apply_piece(p, key, piece, mode, jr, result, today):
    """A piece somebody brought (Studio.py checks who may play it). Stars per mode, practice reward only."""
    lv = piece_level(key, piece, mode)
    if lv is None:
        raise GameError("That piece can't be played this way.")
    return _apply_tune(p, "pieces", key, mode, lv, jr, result, today)


def piece_level(key, piece, mode):
    return SG.build(piece["title"], piece["r"], piece.get("l") or "", int(piece["bpm"]), 2, mode, "piece-" + key)


def _apply_tune(p, shelf, key, mode, lv, jr, result, today):
    data = lv["data"]
    acc, clean = _score_run(data, result)
    if acc < data["pass"]:
        raise GameError("You need %d%% accuracy to clear this." % data["pass"])
    stars = min(1, _stars(data, acc)) if clean["speed"] < 1 else _stars(data, acc)
    rec = dict(p[shelf].get(key) or {})
    old = rec.get(mode, 0)
    first_clear = old == 0
    rec[mode] = max(old, stars)
    p[shelf][key] = rec
    R: dict = C.REWARDS
    label = SG.MODE_NAMES[mode]
    if first_clear and shelf == "songs":
        xp, ducats = R["song_xp"][mode], R["song_ducats"][mode]
        xp_parts, d_parts = [["First clear · " + label, xp]], [["First clear · " + label, ducats]]
    else:
        xp, ducats = R["xp_replay"], R["ducats_replay"]
        xp_parts, d_parts = [["Practice", xp]], [["Practice", ducats]]
    rank_before = rank_of(p["xp"])["idx"]
    p["xp"] += xp
    p["ducats"] += ducats
    p["stats"]["xp_earned"] += xp
    p["stats"]["ducats_earned"] += ducats
    _add_stats(p, clean)
    _log(p, today, min(clean["time"], LOG_RUN_CAP), True, "%s:%s:%s" % (shelf[0], key, mode))
    place = key if shelf == "songs" else "p." + key
    note_bars(p, lambda step: place, result.get("bars"))
    report = {"song" if shelf == "songs" else "piece": key, "mode": mode, "accuracy": acc, "stars": stars,
              "best_stars": rec[mode], "new_stars": max(0, stars - old), "first_clear": first_clear, "score": clean["score"],
              "combo": clean["combo"], "xp": xp, "ducats": ducats, "xp_parts": xp_parts, "ducat_parts": d_parts,
              "codex": [], "unlocked": [], "conquered": None, "mastered": None,
              "rank_up": rank_of(p["xp"])["name"] if rank_of(p["xp"])["idx"] > rank_before else None,
              "new_badges": check_badges(p, jr, today)}
    return p, report


def apply_loop(p, where, bar, held, seconds, today):
    """A finished loop of one bar: its time counts as practice, and a bar that was held at full speed is no longer hard."""
    if not (isinstance(where, str) and HARD_WHERE.match(where) and isinstance(bar, str) and HARD_BAR.match(bar)):
        raise GameError("That bar can't be found any more.")
    _log(p, today, _num(seconds, 1, LOG_RUN_CAP), True, "b:%s:%s" % (where, bar) if held else None)
    bars = p["hard"].get(where)
    was = bool(bars and bar in bars)
    if held and bars:
        bars.pop(bar, None)
        p["hard"] = _clean_hard(p["hard"])
    return p, {"loop": where, "bar": bar, "held": bool(held), "was_hard": was}


def apply_log(p, seconds, kind, where, bars, today):
    """Playing time that no finished run reported: failed or quit runs ("run"), Practice Room sessions ("room"). A failed run
    also tells which bars were missed: where is a song key, "p.<piece>" or "l.<level key>"."""
    secs = _num(seconds, 0, LOG_CALL_CAP)
    if secs >= 1:
        _log(p, today, secs, run=(kind == "run"))
    if isinstance(where, str) and where:
        note_bars(p, _level_place(where[2:]) if where.startswith("l.") else (lambda step: where), bars)
    return p, {"logged": int(secs)}


def apply_buy(p, kind, key, jr, today):
    item = C.SHOP_BY_KEY.get(kind, {}).get(key)
    if not item:
        raise GameError("That isn't in the shop.")
    if key in p["owned"][kind]:
        raise GameError("You already own it.")
    if p["ducats"] < item["price"]:
        raise GameError("Not enough ducats.")
    p["ducats"] -= item["price"]
    p["owned"][kind].append(key)
    p["equip"][kind] = key
    return p, {"kind": kind, "key": key, "new_badges": check_badges(p, jr, today)}


def apply_equip(p, kind, key):
    if kind not in C.SHOP or key not in p["owned"][kind]:
        raise GameError("You don't own that yet.")
    p["equip"][kind] = key
    return p, {"kind": kind, "key": key}


# ---------------------------------------------------------------- signed-in players

def _user():
    u = anvil.users.get_user()
    if u is None:
        raise anvil.server.PermissionDenied("Please sign in.")
    return u


def is_admin(u):
    if u is None:
        return False
    if u["is_admin"]:
        return True
    if AdminAccess.may_promote(u):
        u["is_admin"] = True
        return True
    return False


def public_name(u, fallback="A player"):
    """What other people may see: the name this person typed. Older versions filled an empty name with the first part of the
    email address, so a name equal to that isn't shown either."""
    if u is None:
        return fallback
    name = (u["display_name"] or "").strip()
    mail = (u["email"] or "").split("@")[0][:24].strip()
    return fallback if not name or name.lower() == mail.lower() else name


def _me(u):
    """The player's own view: named = others see the typed name on the leaderboards, otherwise "A player"."""
    name = public_name(u, "")
    return {"name": name or "Traveller", "named": bool(name), "email": u["email"], "is_admin": is_admin(u), "guest": False}


def _load(u):
    return normalize(u["progress"]) if u["progress"] else new_progress()


def _ok(p, jr, today, me, report=None, full=True):
    out = view(p, jr, today, me, full)
    out["ok"] = True
    if report is not None:
        out["report"] = report
    return out


def _run(fn, *args):
    try:
        return fn(*args)
    except GameError as e:
        return {"ok": False, "error": str(e)}


def _level_row(level_key, jr):
    for t in jr:
        for l in t["levels"]:
            if l["key"] == level_key:
                return l
    raise GameError("That level doesn't exist any more.")


@anvil.server.callable
def get_state(today=None):
    ensure_seeded()
    u = _user()
    t = _client_today(today)
    jr = journey()
    p = _load(u)
    if u["progress"] is None:
        u["progress"] = p
    u["last_played"] = _now()
    return _ok(p, jr, t, _me(u))


def _user_action(today, fn):
    u = _user()
    t = _client_today(today)
    jr = journey()

    def go():
        p, report = fn(_load(u), jr, t)
        u["progress"] = p
        u["last_played"] = _now()
        return _ok(p, jr, t, _me(u), report, full=False)
    return _run(go)


@anvil.server.callable
def finish_level(level_key, result, today=None):
    u = _user()

    def fn(p, jr, t):
        lv = _level_row(level_key, jr)
        p, report = apply_finish(p, lv, jr, result, t)
        row = lv["_row"]
        row["clears"] = (row["clears"] or 0) + 1
        if report["slow"]:
            report["leaderboard"] = None  # leaderboards hold full-speed runs only
        else:
            _save_score(u, row, report["score"], report["accuracy"], p["levels"][level_key]["stars"])
            report["leaderboard"] = _board(row, u)
        return p, report
    return _user_action(today, fn)


@anvil.server.callable
def finish_daily(result, today=None):
    return _user_action(today, lambda p, jr, t: apply_daily(p, jr, t, result))


@anvil.server.callable
def finish_song(key, mode, result, today=None):
    return _user_action(today, lambda p, jr, t: apply_song(p, key, mode, jr, result, t))


@anvil.server.callable
def log_practice(seconds, kind="run", today=None, where=None, bars=None):
    return _user_action(today, lambda p, jr, t: apply_log(p, seconds, kind, where, bars, t))


@anvil.server.callable
def finish_loop(where, bar, held, seconds, today=None):
    return _user_action(today, lambda p, jr, t: apply_loop(p, where, bar, held, seconds, t))


@anvil.server.callable
def finish_piece(key, mode, token, result, today=None):
    from . import Studio
    piece = Studio.piece_for(key, token)
    if piece is None:
        return {"ok": False, "error": Studio.NO_PIECE}
    return _user_action(today, lambda p, jr, t: apply_piece(p, key, piece, mode, jr, result, t))


@anvil.server.callable
def buy(kind, key, today=None):
    return _user_action(today, lambda p, jr, t: apply_buy(p, kind, key, jr, t))


@anvil.server.callable
def equip(kind, key, today=None):
    return _user_action(today, lambda p, jr, t: apply_equip(p, kind, key))


@anvil.server.callable
def set_name(name, today=None):
    u = _user()
    name = re.sub(r"\s+", " ", str(name or "")).strip()[:24]
    if len(name) < 2:
        return {"ok": False, "error": "Pick a name with at least 2 letters."}
    if "@" in name or "://" in name or name.lower() == (u["email"] or "").split("@")[0][:24].lower():
        return {"ok": False, "error": "Pick a nickname that doesn't show your email address: other players see it."}
    u["display_name"] = name
    return get_state(today)


@anvil.server.callable
def import_guest(progress, today=None):
    """After sign-up: adopt the guest's browser progress if the account has none yet."""
    u = _user()
    mine = _load(u)
    g = normalize(progress)
    if not mine["levels"] and not mine["xp"] and (g["levels"] or g["xp"] or g["ducats"]):
        jr = journey()
        known = {l["key"] for t in jr for l in t["levels"]}
        g["levels"] = {k: v for k, v in g["levels"].items() if k in known}
        u["progress"] = g
    return get_state(today)


def _save_score(u, level_row, score, accuracy, stars):
    row = app_tables.scores.get(user=u, level=level_row)
    if row is None:
        app_tables.scores.add_row(user=u, level=level_row, score=float(score), accuracy=float(accuracy),
                                  stars=float(stars), at=_now())
    else:
        if score > (row["score"] or 0):
            row["score"] = float(score)
            row["at"] = _now()
        row["accuracy"] = float(max(accuracy, row["accuracy"] or 0))
        row["stars"] = float(max(stars, row["stars"] or 0))


def _board(level_row, u=None, n=10):
    rows = list(app_tables.scores.search(tables.order_by("score", ascending=False), level=level_row))
    out = []
    you = None
    for i, r in enumerate(rows):
        usr = r["user"]
        if i >= n and usr != u:
            continue  # only the top n and your own row are shown: don't fetch every player's name
        name = public_name(usr)
        entry = {"rank": i + 1, "name": name, "score": int(r["score"] or 0), "accuracy": r["accuracy"] or 0,
                 "stars": int(r["stars"] or 0), "you": usr == u}
        if i < n:
            out.append(entry)
        if usr == u:
            you = entry
    return {"top": out, "you": you, "total": len(rows)}


@anvil.server.callable
def leaderboard(level_key):
    row = app_tables.levels.get(key=level_key)
    if row is None:
        return {"top": [], "you": None, "total": 0}
    return _board(row, anvil.users.get_user())


# ---------------------------------------------------------------- guests (progress lives in the browser)

GUEST = {"name": "Traveller", "email": None, "is_admin": False, "guest": True}


def _guest(progress, today, fn=None):
    ensure_seeded()
    t = _client_today(today)
    jr = journey()
    p = normalize(progress)
    if fn is None:
        return _ok(p, jr, t, GUEST)

    def go():
        p2, report = fn(p, jr, t)
        return _ok(p2, jr, t, GUEST, report, full=False)
    return _run(go)


@anvil.server.callable
def guest_state(progress, today=None):
    return _guest(progress, today)


@anvil.server.callable
def guest_finish_level(progress, level_key, result, today=None):
    def fn(p, jr, t):
        lv = _level_row(level_key, jr)
        p, report = apply_finish(p, lv, jr, result, t)
        report["leaderboard"] = None if report["slow"] else _board(lv["_row"], None)
        return p, report
    return _guest(progress, today, fn)


@anvil.server.callable
def guest_finish_song(progress, key, mode, result, today=None):
    return _guest(progress, today, lambda p, jr, t: apply_song(p, key, mode, jr, result, t))


@anvil.server.callable
def guest_log_practice(progress, seconds, kind="run", today=None, where=None, bars=None):
    return _guest(progress, today, lambda p, jr, t: apply_log(p, seconds, kind, where, bars, t))


@anvil.server.callable
def guest_finish_loop(progress, where, bar, held, seconds, today=None):
    return _guest(progress, today, lambda p, jr, t: apply_loop(p, where, bar, held, seconds, t))


@anvil.server.callable
def guest_finish_piece(progress, key, mode, token, result, today=None):
    from . import Studio
    piece = Studio.piece_for(key, token)
    if piece is None:
        return {"ok": False, "error": Studio.NO_PIECE}
    return _guest(progress, today, lambda p, jr, t: apply_piece(p, key, piece, mode, jr, result, t))


@anvil.server.callable
def guest_finish_daily(progress, result, today=None):
    return _guest(progress, today, lambda p, jr, t: apply_daily(p, jr, t, result))


@anvil.server.callable
def guest_buy(progress, kind, key, today=None):
    return _guest(progress, today, lambda p, jr, t: apply_buy(p, kind, key, jr, t))


@anvil.server.callable
def guest_equip(progress, kind, key, today=None):
    return _guest(progress, today, lambda p, jr, t: apply_equip(p, kind, key))
