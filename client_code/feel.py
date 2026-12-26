"""Play by feel: small exercises in how something is played, not which keys.

Two kinds, and they answer differently:
    a measured task   loud and soft, growing, an accent, short and long. The app compares what was played with what was asked
                      and says it in numbers. Loudness needs keys that measure it: MIDI, or the touch and mouse piano (lower on the
                      key is louder). The computer keyboard and the microphone don't, so those players get the lengths instead.
    a mood            "a lullaby", "a storm". There is no right answer: say(m, mood) describes what was played next to the words
                      people use for that mood, and never marks it.
"""
from . import dr

FIVE = [60, 62, 64, 65, 67]
TASKS: list = [
    {"key": "soft-loud", "name": "Soft, then loud", "by": "vel", "notes": FIVE + FIVE, "shape": [.35] * 5 + [.9] * 5,
     "ask": "Play five notes softly, then the same five loudly."},
    {"key": "grow", "name": "Growing (crescendo)", "by": "vel", "notes": FIVE + [69, 71, 72], "shape": [.3, .38, .47, .56, .65, .74, .84, .95],
     "ask": "Start as softly as you can and make each note a little louder."},
    {"key": "fade", "name": "Fading (diminuendo)", "by": "vel", "notes": [72, 71, 69, 67, 65, 64, 62, 60], "shape": [.95, .84, .74, .65, .56, .47, .38, .3],
     "ask": "Start loud and let every note be a little softer."},
    {"key": "accent", "name": "One, two, three", "by": "vel", "notes": [60, 64, 67] * 3, "shape": [.9, .45, .45] * 3,
     "ask": "Lean on the first of every three notes, like a waltz."},
    {"key": "short", "name": "Short (staccato)", "by": "len", "notes": FIVE + FIVE[::-1], "shape": [.25] * 10,
     "ask": "Touch each key and leave it at once, with a gap before the next."},
    {"key": "long", "name": "Joined (legato)", "by": "len", "notes": FIVE + FIVE[::-1], "shape": [1] * 10,
     "ask": "Hold each key until the next one is down, so nothing breaks."},
]
MOODS: list = [
    {"key": "lullaby", "name": "A lullaby", "picture": "Somebody is almost asleep.", "often": "soft, slow, joined notes", "want": {"soft", "slow", "joined"}},
    {"key": "storm", "name": "A storm", "picture": "Wind, dark clouds, rain on the window.", "often": "loud, quick, many low notes", "want": {"loud", "quick", "low"}},
    {"key": "cat", "name": "A cat on tiptoe", "picture": "It hopes nobody hears it.", "often": "soft, short notes with gaps", "want": {"soft", "short"}},
    {"key": "march", "name": "A proud march", "picture": "A band comes around the corner.", "often": "loud, short, even notes", "want": {"loud", "short", "even"}},
    {"key": "goodbye", "name": "Saying goodbye", "picture": "The train leaves. You wave until it is gone.", "often": "slow, joined, getting softer", "want": {"slow", "joined", "fading"}},
]


def measures_loudness(src):
    return src in ("midi", "mouse")


def _pct(v):
    return int(round(100.0 * v / 127))


def judge(task, r):
    """(title, [lines], good) for a measured task. r = {"src", "m": measurements}."""
    m, src = r["m"], r["src"]
    if task["by"] == "vel" and not measures_loudness(src):
        return ("These keys can't tell loud from soft",
                ["The computer keyboard and the microphone send no loudness the app can trust, so this one isn't judged.",
                 "Try Short or Joined with these keys, or play this one on a MIDI or touch piano."], None)
    v, lens = m["vels"], m["lens"]
    k = task["key"]
    if k == "soft-loud":
        a, b = sum(v[:5]) / 5.0, sum(v[5:]) / max(1.0, float(len(v[5:])))
        good = b - a >= 18
        return ("A clear step" if good else "The two halves sound alike", ["Soft half: %d%%. Loud half: %d%%." % (_pct(a), _pct(b)),
                "The ear hears a step from about 15%." if good else "Make the soft half softer. That's easier than hitting harder."], good)
    if k in ("grow", "fade"):
        seq = v if k == "grow" else v[::-1]
        steps = len([1 for a, b in zip(seq, seq[1:]) if b >= a - 3])
        rise = seq[-1] - seq[0] if seq else 0
        good = rise >= 22 and steps >= len(seq) - 2
        return ("That grew" if good and k == "grow" else "That faded" if good else "Not a steady line yet",
                ["From %d%% to %d%%. %d of %d steps went the right way." % (_pct(v[0]), _pct(v[-1]), steps, len(seq) - 1),
                 "Aim the whole line at its last note." if not good else "Now try it over a melody you know."], good)
    if k == "accent":
        ones = [x for i, x in enumerate(v) if i % 3 == 0]
        rest = [x for i, x in enumerate(v) if i % 3]
        gap = sum(ones) / max(1, len(ones)) - sum(rest) / max(1, len(rest))
        good = gap >= 12
        return ("It dances" if good else "All three weigh the same", ["First notes: %d%%. The others: %d%%." % (_pct(sum(ones) / max(1, len(ones))), _pct(sum(rest) / max(1, len(rest))))], good)
    hold = m["hold"]
    if k == "short":
        good = hold <= 0.5
        return ("Light and short" if good else "Still a bit long", ["Each key was down for %d%% of the time until the next one (%d ms on average)." % (round(hold * 100), round(m["len"])),
                "Half or less sounds short."], good)
    good = hold >= 0.88
    return ("Nicely joined" if good else "There are gaps", ["Each key was down for %d%% of the time until the next one." % round(hold * 100), "From about 90% the notes join up."], good)


def describe(r):
    """What was played, in words: a set of plain words and one sentence."""
    m = r["m"]
    words, said = set(), []
    if measures_loudness(r["src"]):
        loud = _pct(m["loud"])
        w = "soft" if loud < 50 else "loud" if loud > 74 else "medium loud"
        words.add(w)
        said.append(w)
        if m["last"] < m["first"] - 14:
            words.add("fading")
            said.append("getting softer")
        elif m["last"] > m["first"] + 14:
            said.append("growing")
        if m["spread"] < 22:
            words.add("even")
            said.append("even")
    pace = m["pace"]
    w = "slow" if pace < 80 else "quick" if pace > 190 else "walking pace"
    words.add(w)
    said.append("%s (%d notes a minute)" % (w, round(pace)))
    w = "short" if m["hold"] < 0.55 else "joined" if m["hold"] > 0.85 else "neither short nor joined"
    words.add(w)
    said.append(w + " notes" if w != "neither short nor joined" else "notes of middle length")
    if m["low3"] > 0.4:
        words.add("low")
        said.append("many low notes")
    return words, ", ".join(said)


def say(mood, r):
    words, line = describe(r)
    same = sorted(mood["want"] & words)
    out = ["You played it %s." % line, "People often use %s for this." % mood["often"]]
    out.append("You share %s with that." % " and ".join(same) if same else "Yours is different, and that is allowed. Would a listener guess the picture?")
    if not measures_loudness(r["src"]):
        out.append("These keys don't send loudness, so it isn't mentioned.")
    return "Your version of %s" % mood["name"].lower(), out


def play_task(task):
    return dr.js({k: task.get(k) for k in ("key", "by", "notes", "shape")})
