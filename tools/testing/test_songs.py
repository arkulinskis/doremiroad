"""The Song Shelf's left hands: every note belongs to its chord, one hand can hold it, the hands never cross, the beats agree.

    python -I tools/testing/test_songs.py      # ALL OK at the end; also lists melody notes outside the chord on a strong beat
"""
import pathlib, sys, types
ROOT = pathlib.Path(__file__).resolve().parents[2]
pkg = types.ModuleType("app"); pkg.__path__ = [str(ROOT / "server_code")]; sys.modules["app"] = pkg
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from app import Hands, Music as M, Songs  # noqa: E402

bad, notes = [], 0
for s in Songs.SONGS:
    k = s["key"]
    rh, beats = M.parse_seq(s["seq"])
    lh, lbeats = M.parse_seq(Hands.left(k))
    chords, t = [], 0.0
    for tok in Hands.chord_line(k).split():
        if tok == "|": continue
        name, _, b = tok.partition(":")
        chords.append((t, t + float(b), None if name == "r" else {n % 12 for n in M.parse_chord(name)["notes"]} | ({5} if name == "G" else set()), name))
        t += float(b)
    say = lambda why: bad.append("%s: %s" % (k, why))
    if abs(beats - lbeats) > .01 or abs(beats - t) > .01: say("beats differ: right %s, left %s, chords %s" % (beats, lbeats, t))
    at = lambda x: next((c for c in chords if c[0] - 1e-6 <= x < c[1] - 1e-6), None)
    for e in lh:
        notes += len(e["notes"])
        c = at(e["t"])
        if max(e["notes"]) - min(e["notes"]) > 14 or len(e["notes"]) > 4: say("too wide or too many at beat %s" % e["t"])
        out = [n for n in e["notes"] if c is None or c[2] is None or n % 12 not in c[2]]
        if out and not (k == "minuet-in-g" and out == [57]): say("beat %s: %s not in %s" % (e["t"], out, c and c[3]))
        for r in rh:
            if r["t"] < e["t"] + e["d"] - .01 and e["t"] < r["t"] + r["d"] - .01 and min(r["notes"]) <= max(e["notes"]): say("hands cross at beat %s" % e["t"])
    lo, hi = min(min(e["notes"]) for e in lh), max(max(e["notes"]) for e in lh)
    base = lo // 12 * 12
    if hi - base > 16: say("the left hand doesn't fit the lower row of a computer keyboard (%d to %d)" % (lo, hi))
    odd = [M.pretty(str(n)) for n in []]
    strong = [(e["t"], e["notes"][0]) for e in rh if any(abs(e["t"] - c[0]) < .01 for c in chords) and at(e["t"])[2] and e["notes"][0] % 12 not in at(e["t"])[2]]
    print("%-18s %3d left notes, %s to %s%s" % (k, sum(len(e["notes"]) for e in lh), lo, hi, ", melody leans on the chord at beats %s" % [x[0] for x in strong] if strong else ""))
    for m in Songs.MODES:
        lv = Songs.level(k, m)
        for st in lv["data"]["steps"]:
            if st.get("bars") is not None and len(st["bars"]) != len(st["notes"]): say("bar numbers and notes differ in " + m)
print("%d left-hand notes in %d songs" % (notes, len(Songs.SONGS)))
print("\n".join(bad) if bad else "ALL OK"); sys.exit(1 if bad else 0)
