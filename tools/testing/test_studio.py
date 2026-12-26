"""The studio, own pieces, practice diary and recitals: who may read what, and that old progress is untouched.

    python -I tools/testing/test_studio.py      # prints ALL OK at the end
"""
import datetime as dt
import io
import json
import pathlib
import shutil
import sys
import tempfile
import wave

HERE = pathlib.Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
tmp = pathlib.Path(tempfile.mkdtemp(prefix="drstudio-"))
shutil.copytree(PROJECT / "server_code", tmp / "app")
(tmp / "app" / "__init__.py").write_text("")
sys.path[:0] = [str(HERE / "mock"), str(tmp)]

import anvil  # noqa: E402
import anvil.secrets  # noqa: E402
import anvil.server  # noqa: E402
import anvil.users  # noqa: E402
anvil.secrets.SECRETS["admin_emails"] = "admin@example.com"
from anvil.tables import app_tables as T  # noqa: E402
from app import Game as G, Levels as L, Lifetime, Recitals as R, Shared as H, Songs as SG, Studio as S  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FAILS = []


def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


TODAY = H.now().date()
day = TODAY.isoformat()


def user(email):
    return T.users.add_row(email=email, signed_up=H.now(), enabled=True)


def be(u):
    anvil.users.CURRENT[0] = u
    anvil.server.session._d.clear()


def denied(fn, *a):
    try:
        r = fn(*a)
    except anvil.server.PermissionDenied:
        return True
    return not r["ok"]


def result(data, acc=1.0, **extra):
    tot = L.totals(data)
    r = {"items": tot["items"], "hits": tot["items"] * acc, "score": 100, "combo": 1, "perfects": 1, "notes": 1, "chords": 0, "ear": 0,
         "quiz": 0, "time": 90, "midi": False}
    r.update(extra)
    return r


def wav(seconds=3, rate=16000):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(rate), w.writeframes(b"\1\0" * int(rate * seconds))
    return anvil.BlobMedia("audio/wav", b.getvalue(), "x.wav")


EV = [[i * 250, 1 - i % 2, 60 + i // 2, 80] for i in range(12)]
lee, max_, kid = user("lee@example.com"), user("max@example.com"), user("kid.fullname@example.com")

# ---- old progress stays what it was
old = {"v": 1, "xp": 900, "ducats": 77, "levels": {"ivory-1": {"stars": 2, "best": 88, "score": 500, "clears": 3, "c1": True, "c3": False}},
       "songs": {"jingle-bells": {"learn": 3, "practice": 2}}, "log": {day: {"s": 600, "r": 3, "c": ["s:jingle-bells:practice"]}},
       "daily": {"last": day, "streak": 4, "best": 9}}
a = G.normalize(old)
b = G.normalize(json.loads(json.dumps(a)))
ok(a == b and a["xp"] == 900 and a["songs"] == old["songs"] and a["log"] == old["log"] and a["daily"]["best"] == 9
   and a["levels"]["ivory-1"]["best"] == 88, "progress from before this version reads the same, twice")
ok(a["hard"] == {} and a["pieces"] == {}, "new parts start empty")
ok(set(["learn", "practice", "perform"]) <= set(SG.MODES), "old song ways still exist")

# ---- hard bars from real runs
be(None)
p = G.new_progress()
song = SG.level("ode-to-joy", "practice")["data"] if SG.level("ode-to-joy", "practice") else None
key = "ode-to-joy" if song else SG.SONGS[0]["key"]
song = SG.level(key, "practice")["data"]
for miss in (1, 1, 0, 1, 1):
    r = G.guest_finish_song(p, key, "practice", result(song, .9, bars={"0.r5": miss, "0.r2": 0, "x.y": 1, "0.zz": 1}), day)
    p = r["progress"]
ok(p["hard"] == {key: {"r5": "11011"}}, "bar 5: missed in 4 of 5 tries, clean bars not kept, nonsense ignored")
r = G.guest_log_practice(p, 40, "run", day, key, {"0.r7": 1})
ok(r["progress"]["hard"][key]["r7"] == "1", "a failed run remembers its bars too")
r2 = G.guest_log_practice(p, 40, "run", day)
ok(r2["ok"] and r2["progress"]["hard"] == p["hard"], "the old three-argument log call still works")
r3 = G.guest_finish_loop(p, key, "r5", True, 80, day)
ok(r3["ok"] and "hard" in r3["progress"] and not r3["progress"]["hard"] and r3["progress"]["xp"] == p["xp"], "a held loop clears the bar, no XP")
ok("b:%s:r5" % key in r3["progress"]["log"][day]["c"], "a held loop is in the practice log")
ok(not G.guest_finish_loop(p, "../x", "r5", True, 80, day)["ok"], "a made-up place is refused")
lv = L.LEVELS[0]
r = G.guest_finish_level(G.new_progress(), lv["key"], result(lv["data"], 1, bars={"1.r3": 1}), day)
ok(r["progress"]["hard"] == {"l.%s.1" % lv["key"]: {"r3": "1"}}, "road levels remember the step and the bar")

# ---- the studio
ok(denied(S.studio_home, day), "a guest can't open a teacher's studio")
be(lee)
ok(S.studio_home(day)["studio"] is None, "no studio at first")
ok(not S.studio_save("lee@example.com", day)["ok"], "a studio name isn't an email address")
h = S.studio_save("Ms. Lee", day)
code = h["studio"]["code"]
ok(len(code) == 8 and h["limits"]["students"] in (3, 40), "studio open, code of 8 letters")
be(None)
ok(S.join_peek("ABCDEFGH")["ok"] is False and S.join_peek(code.lower()[:4] + "-" + code[4:])["name"] == "Ms. Lee", "peek shows the studio's name only")
ok(not S.join(code, "mia@example.com", p, day)["ok"] and not S.join(code, "call 514 555 0199", p, day)["ok"], "no address or phone as a nickname")
j = S.join(code, "Mia", p, day)
tok = j["token"]
ok(j["ok"] and j["row"]["nick"] == "Mia" and "note" not in j["row"], "a guest joins with a nickname")
ok(not S.join(code, "mia", p, day)["ok"], "the same nickname twice is refused")
ok(tok not in json.dumps([r._d for r in T.studio_students.search()], default=str), "only the token's hash is stored")
be(lee)
h = S.studio_home(day)
mia = h["students"][0]
ok({k: v for k, v in mia.items() if k != "note"} == j["row"], "the student saw exactly what the teacher sees")
ok("@" not in json.dumps(h["students"]), "no email address in the studio")
n = mia["next"][0]
ok(n["task"] == "b:%s:r5" % key and "4 of the last 5" in n["why"], "first suggestion: the hard bar, with its reason: " + n["why"])
ok(S.studio_note(mia["id"], "Shy about playing loud")["ok"], "teacher's note saved")
h = S.studio_assign(mia["id"], [n["task"], "s:%s:left" % key, "nonsense", "l:no-such"], 15, 5, 7, "Slowly!", day)
ok(h["ok"] and h["given"] == 2 and h["students"][0]["homework"]["x"] == [n["task"], "s:%s:left" % key], "homework given, nonsense dropped")
ok(n["task"] not in [x["task"] for x in h["students"][0]["next"]], "what is already given isn't suggested again")
be(None)
m = S.my_studio(tok, r3["progress"], day)
ok(m["homework"]["t"] == "Ms. Lee" and m["row"]["homework"]["done"][0] is True, "the homework reaches the student and ticks itself")
ok("Shy" not in json.dumps(m), "the private note never reaches the student")
be(max_)
ok(denied(S.studio_note, mia["id"], "x") and denied(S.studio_assign, mia["id"], ["d"]) and denied(S.studio_remove, mia["id"])
   and denied(S.studio_diary, mia["id"]) and denied(S.studio_clear_homework, mia["id"]), "a teacher without a studio can't touch the student")
S.studio_save("Max", day)
ok(denied(S.studio_note, mia["id"], "x") and denied(S.studio_assign, mia["id"], ["d"]) and denied(S.studio_remove, mia["id"])
   and denied(S.studio_diary, mia["id"]) and S.studio_home(day)["students"] == [], "another teacher sees and changes nothing")
be(None)
ok(denied(S.studio_note, mia["id"], "x") and denied(S.studio_diary, mia["id"]) and denied(S.my_studio, "x" * 32, {}, day), "a guest without the key gets nothing")

# ---- the diary
d = S.diary_send(tok, "Sounded better today", "Ode to Joy", "notes", EV)
ok(d["ok"] and d["diary"][0]["kind"] == "notes", "a recording of notes is sent")
d = S.diary_send(tok, "", "", "audio", None, wav(5))
ok(d["ok"] and any(x["seconds"] == 5 for x in d["diary"]), "a sound recording is sent")
ok(not S.diary_send(tok, "", "", "audio", None, wav(70))["ok"] and not S.diary_send(tok, "", "", "audio", None, wav(3, 44100))["ok"]
   and not S.diary_send(tok, "", "", "audio", None, anvil.BlobMedia("audio/wav", b"<html>" * 900))["ok"], "too long, wrong kind or not a sound: refused")
ok(not S.diary_send(tok, "", "", "notes", [[0, 1, 300, 80]] * 9)["ok"] and not S.diary_send("y" * 32, "", "", "notes", EV)["ok"], "bad notes and strangers refused")
did = d["diary"][0]["id"]
ok(S.diary_open(did, tok)["ok"] and denied(S.diary_open, did) and denied(S.diary_open, did, "z" * 32), "the student hears it, a guest doesn't")
be(max_)
ok(denied(S.diary_open, did) and denied(S.diary_delete, did), "another teacher can't hear or delete it")
be(lee)
ok(S.diary_open(did)["ok"] and len(S.studio_diary(mia["id"])["diary"]) == 2, "the student's own teacher hears it")

# ---- own pieces
PC = {"title": "Little March", "r": "C4 E4 G4 E4 | C4+E4:2 G4:2", "l": "C3:2 G2:2 | C3+G3:4", "bpm": 90}
ok(not S.piece_save(None, PC, False, True)["ok"], "a piece needs the rights tick")
ok(not S.piece_save(None, dict(PC, r="C4 E4 <script>"), True, True)["ok"], "text that isn't notes is refused")
ok("reach" in S.piece_save(None, dict(PC, l="C2+E3+C4:4"), True, True)["error"], "a chord too wide for one hand is refused, with the reason")
s = S.piece_save(None, PC, True, True)
pk = s["key"]
ok(s["ok"] and s["pieces"][0]["hands"] == 2, "a piece with two hands is saved")
ok(S.piece_open(pk)["mine"] and set(S.piece_open(pk)["modes"]) == set(SG.MODES), "the owner opens it, all ways to play")
be(max_)
ok(denied(S.piece_open, pk) and denied(S.piece_delete, pk) and denied(S.piece_save, pk, PC, True, True), "another teacher can't open, change or delete it")
be(None)
ok(denied(S.piece_open, pk) and S.piece_open(pk, tok)["ok"] and not S.piece_open(pk, tok)["mine"], "a guest can't open it, the teacher's student can")
r = G.guest_finish_piece(p, pk, "both", tok, result(S.piece_open(pk, tok)["modes"]["both"]["data"], .95), day)
ok(r["ok"] and r["progress"]["pieces"][pk]["both"] >= 2 and "p:%s:both" % pk in r["progress"]["log"][day]["c"], "the student plays it, stars kept")
ok(not G.guest_finish_piece(p, pk, "both", None, result(song), day)["ok"], "no key, no piece")
be(lee)
S.piece_save(pk, PC, True, False)
be(None)
ok(denied(S.piece_open, pk, tok), "a piece the teacher un-shares closes for students")
be(lee)
S.piece_save(pk, PC, True, True)

# ---- the one-time price: numbers, and nothing that was free
Lifetime.unlocked, keep = (lambda u=None, s=None, was_free=False: False), Lifetime.unlocked
f = S.piece_save(None, dict(PC, title="Second"), True, True)
ok(not f["ok"] and f["full"], "free: one own piece, the second one shows the offer")
be(None)
for nm in ("Ben", "Cleo"):
    be(None)
    ok(S.join(code, nm, {}, day)["ok"], "free: student %s joins" % nm)
be(None)
ok("full" in S.join(code, "Dan", {}, day)["error"], "free: the fourth student doesn't fit")
Lifetime.unlocked = keep
be(None)
ok(S.join(code, "Dan", {}, day)["ok"], "with the studio unlocked (or payments off) the fourth joins")

# ---- a signed-in student
be(kid)
j2 = S.join(code, "Kit", None, day)
ok(j2["ok"] and "kid.fullname" not in json.dumps(j2), "an account joins, the email address stays out")
ok(S.my_studio(None, None, day)["ok"], "a signed-in student is known without the key")
ok(not S.join(code, "Kit2", None, day)["ok"], "one studio per account")

# ---- recitals
be(None)
ok(denied(R.recitals_mine), "a guest has no recitals to manage")
be(lee)
end = (TODAY + dt.timedelta(days=10)).isoformat()
ok(not R.recital_save(None, {"title": "Winter", "date": day, "ends": (TODAY + dt.timedelta(days=90)).isoformat()})["ok"], "a page can't stay open for ever")
rc = R.recital_save(None, {"title": "Winter recital", "date": day, "ends": end, "intro": "Welcome"})["recitals"][0]
be(None)
stg = R.recital_stage(rc["play"])
ok(stg["ok"] and any(c["key"] == "p:" + pk for c in stg["pieces"]), "players choose from the shelf and the owner's pieces")
ok(denied(R.recital_stage, rc["listen"]) and denied(R.recital_open, rc["play"]) and denied(R.recital_open, "a" * 32), "each link does one job")
ok(not R.recital_send(rc["play"], "Mia", "My heart will go on", "notes", EV)["ok"], "no free titles")
one = R.recital_send(rc["play"], "Mia", "s:" + key, "notes", EV)
two = R.recital_send(rc["play"], "Ben", "p:" + pk, "audio", None, wav(6))
ok(one["ok"] and two["ok"] and R.recital_open(rc["listen"])["items"] == [], "sent, and not public until the owner puts it on the programme")
be(lee)
items = R.recitals_mine()["recitals"][0]["items"]
ok(denied(R.recital_hear, "nope") and R.recital_hear(items[0]["id"])["ok"], "the owner listens first")
be(None)
ok(denied(R.recital_hear, items[0]["id"], rc["listen"]), "a hidden recording can't be fetched by its id")
be(max_)
ok(denied(R.recital_item, items[0]["id"], "show") and denied(R.recital_delete, rc["id"]) and denied(R.recital_save, rc["id"], {"title": "Mine", "date": day, "ends": end})
   and denied(R.recital_hear, items[0]["id"]), "another teacher can't touch it")
be(lee)
R.recital_item(items[0]["id"], "show"), R.recital_item(items[1]["id"], "show"), R.recital_item(items[1]["id"], "up")
be(None)
o = R.recital_open(rc["listen"])
ok([x["nick"] for x in o["items"]] == ["Ben", "Mia"] and "@" not in json.dumps(o), "the programme in the owner's order")
ok(R.recital_hear(o["items"][0]["id"], rc["listen"])["audio"] is not None, "the audience hears it")
ok(R.recital_take_back(one["token"])["ok"] and len(R.recital_open(rc["listen"])["items"]) == 1 and denied(R.recital_take_back, one["token"]), "the player takes the recording back")
T.recitals.search()[0]["ends"] = (TODAY - dt.timedelta(days=1)).isoformat()
ok(denied(R.recital_open, rc["listen"]) and len(T.recital_items.search()) == 0, "after the end date: closed, recordings deleted")

# ---- leaving and closing
be(None)
ok(S.studio_leave(tok)["ok"] and len(T.studio_diary.search()) == 0, "leaving deletes the row and the recordings")
ok(S.my_studio(tok, p, day).get("gone"), "and the key is dead")
be(lee)
ok("Mia" not in json.dumps(S.studio_home(day)), "the teacher no longer sees anything of it")
ok(S.studio_close()["ok"] and len(T.studio_students.search()) == 0 and len(T.pieces.search()) == 1, "closing removes every student, keeps the pieces")

print("\nALL OK" if not FAILS else "\n%d FAILED" % len(FAILS))
sys.exit(1 if FAILS else 0)
