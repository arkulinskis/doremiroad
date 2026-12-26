# Songs — Server Module (no callables). The Song Shelf: public-domain melodies that are open from the first minute,
# each playable three ways, built as ordinary level dicts so the engine and the result check stay the same:
#
#   learn     one `notes` step per phrase, the glowing key waits for you (no timing)
#   practice  a rush at 70% of the song's tempo, note names on the falling notes
#   perform   a rush at full tempo (names only on the easier songs)
#   right     the tune at 70%, the app plays the left hand (Hands.py)
#   left      the left hand at 70%, the app plays the tune
#   both      both hands at 70%, both scored
#
# Every melody here is traditional or long out of copyright, written out by hand, in C position where
# the tune allows. Format: Music.parse_seq ("E4:2" = two beats, "r" = a one-beat rest, "|" = a bar line).
# New song: add it to SONGS (keys are permanent: progress is stored under them) and run tools/testing/test_server.py.
from . import Hands
from . import Levels as L
from . import Music as M

ONE_HAND = ("learn", "practice", "perform")
MODES = ONE_HAND + ("right", "left", "both")
MODE_NAMES = {"learn": "Learn", "practice": "Practice", "perform": "Perform", "right": "Right hand", "left": "Left hand",
              "both": "Both hands"}
PRACTICE_SPEED = 0.7
HAND_SPEED = 0.7   # one hand while the app plays the other, and both hands together
PASS = {"learn": 50, "practice": 60, "perform": 60, "right": 60, "left": 60, "both": 60}

JINGLE = ("E4 E4 E4:2 | E4 E4 E4:2 | E4 G4 C4:1.5 D4:0.5 | E4:4 | F4 F4 F4 F4 | F4 E4 E4 E4:0.5 E4:0.5 | "
          "E4 D4 D4 E4 | D4:2 G4:2 | E4 E4 E4:2 | E4 E4 E4:2 | E4 G4 C4:1.5 D4:0.5 | E4:4 | F4 F4 F4 F4 | "
          "F4 E4 E4 E4:0.5 E4:0.5 | G4 G4 F4 D4 | C4:4")
WISH = ("G3 | C4 C4:0.5 D4:0.5 C4:0.5 B3:0.5 | A3 A3 A3 | D4 D4:0.5 E4:0.5 D4:0.5 C4:0.5 | B3 G3 G3 | "
        "E4 E4:0.5 F4:0.5 E4:0.5 D4:0.5 | C4 A3 G3:0.5 G3:0.5 | A3 D4 B3 | C4:2")
DECK = ("G4:1.5 F4:0.5 E4 D4 | C4 D4 E4 C4 | D4:0.5 E4:0.5 F4:0.5 D4:0.5 E4:1.5 D4:0.5 | C4 B3 C4:2 | "
        "G4:1.5 F4:0.5 E4 D4 | C4 D4 E4 C4 | D4:0.5 E4:0.5 F4:0.5 D4:0.5 E4:1.5 D4:0.5 | C4 B3 C4:2 | "
        "D4:1.5 E4:0.5 F4 D4 | E4:1.5 F4:0.5 G4 D4 | E4:0.5 F#4:0.5 G4 A4:0.5 B4:0.5 C5 | B4 A4 G4:2 | "
        "G4:1.5 F4:0.5 E4 D4 | C4 D4 E4 C4 | A4:0.5 A4:0.5 A4:0.5 A4:0.5 G4:1.5 F4:0.5 | E4 D4 C4:2")
TREE = ("G3:0.5 | C4:0.75 C4:0.25 C4 D4 | E4:0.75 E4:0.25 E4:1.5 E4:0.5 | D4:0.5 E4:0.5 F4 B3 | D4 C4 r:0.5 G4:0.5 | "
        "G4:0.5 E4:0.5 A4:1.5 G4:0.5 | G4:0.5 F4:0.5 F4:1.5 F4:0.5 | F4:0.5 D4:0.5 G4:1.5 F4:0.5 | "
        "F4:0.5 E4:0.5 E4 r:0.5 G3:0.5 | C4:0.75 C4:0.25 C4 D4 | E4:0.75 E4:0.25 E4:1.5 E4:0.5 | "
        "D4:0.5 E4:0.5 F4 B3 | D4 C4:1.5")
SILENT = ("G4:1.5 A4:0.5 G4 | E4:3 | G4:1.5 A4:0.5 G4 | E4:3 | D5:2 D5 | B4:3 | C5:2 C5 | G4:3 | "
          "A4:2 A4 | C5:1.5 B4:0.5 A4 | G4:1.5 A4:0.5 G4 | E4:3 | A4:2 A4 | C5:1.5 B4:0.5 A4 | "
          "G4:1.5 A4:0.5 G4 | E4:3 | D5:2 D5 | F5:1.5 D5:0.5 B4 | C5:3 | E5:3 | "
          "C5:1.5 G4:0.5 E4 | G4:1.5 F4:0.5 D4 | C4:3")
JOY = ("C5 B4:0.75 A4:0.25 | G4:1.5 F4:0.5 | E4 D4 | C4:1.5 G4:0.5 | A4:1.5 A4:0.5 | B4:1.5 B4:0.5 | "
       "C5:2 | r:1.5 C5:0.5 | C5:0.5 B4:0.5 A4:0.5 G4:0.5 | G4:0.75 F4:0.25 E4:0.5 C5:0.5 | "
       "C5:0.5 B4:0.5 A4:0.5 G4:0.5 | G4:0.75 F4:0.25 E4:0.5 E4:0.5 | E4:0.5 E4:0.5 E4:0.5 E4:0.25 F4:0.25 | "
       "G4:1.5 F4:0.25 E4:0.25 | D4:0.5 D4:0.5 D4:0.5 D4:0.25 E4:0.25 | F4:1.5 E4:0.25 D4:0.25 | "
       "E4:0.5 C5 A4:0.5 | G4:0.75 F4:0.25 E4:0.5 F4:0.5 | E4 D4 | C4:2")
TWINKLE = ("C4 C4 G4 G4 | A4 A4 G4:2 | F4 F4 E4 E4 | D4 D4 C4:2 | G4 G4 F4 F4 | E4 E4 D4:2 | "
           "G4 G4 F4 F4 | E4 E4 D4:2 | C4 C4 G4 G4 | A4 A4 G4:2 | F4 F4 E4 E4 | D4 D4 C4:2")
LONDON = ("G4:1.5 A4:0.5 G4 F4 | E4 F4 G4:2 | D4 E4 F4:2 | E4 F4 G4:2 | G4:1.5 A4:0.5 G4 F4 | E4 F4 G4:2 | "
          "D4:2 G4:2 | E4 C4:3")
ROW = ("C4:1.5 C4:1.5 | C4 D4:0.5 E4:1.5 | E4 D4:0.5 E4 F4:0.5 | G4:3 | "
       "C5:0.5 C5:0.5 C5:0.5 G4:0.5 G4:0.5 G4:0.5 | E4:0.5 E4:0.5 E4:0.5 C4:0.5 C4:0.5 C4:0.5 | "
       "G4 F4:0.5 E4 D4:0.5 | C4:3")
BIRTHDAY = ("G3:0.75 G3:0.25 | A3 G3 C4 | B3:2 G3:0.75 G3:0.25 | A3 G3 D4 | C4:2 G3:0.75 G3:0.25 | "
            "G4 E4 C4 | B3 A3 F4:0.75 F4:0.25 | E4 C4 D4 | C4:3")
SAINTS = ("r C4 E4 F4 | G4:4 | r C4 E4 F4 | G4:4 | r C4 E4 F4 | G4:2 E4:2 | C4:2 E4:2 | D4:4 | "
          "r E4 E4 D4 | C4:3 C4 | E4:2 G4:1.5 G4:0.5 | F4:4 | r C4 E4 F4 | G4:2 E4:2 | C4:2 D4:2 | C4:4")
CANCAN = ("C4:2 D4:0.5 F4:0.5 E4:0.5 D4:0.5 | G4 G4 G4:0.5 A4:0.5 E4:0.5 F4:0.5 | "
          "D4 D4 D4:0.5 F4:0.5 E4:0.5 D4:0.5 | C4:0.5 C5:0.5 B4:0.5 A4:0.5 G4:0.5 F4:0.5 E4:0.5 D4:0.5 | "
          "C4:2 D4:0.5 F4:0.5 E4:0.5 D4:0.5 | G4 G4 G4:0.5 A4:0.5 E4:0.5 F4:0.5 | "
          "D4 D4 D4:0.5 F4:0.5 E4:0.5 D4:0.5 | C4:0.5 G4:0.5 D4:0.5 E4:0.5 C4:2")

SHELVES = [("christmas", "Christmas"), ("favourites", "Favourites")]

# level: 1 easy (C position, simple rhythm) .. 3 hard (black keys, fast notes, no names at full speed)
SONGS: list = [
    {"key": "jingle-bells", "title": "Jingle Bells", "origin": "J. L. Pierpont, 1857", "shelf": "christmas",
     "level": 1, "bpm": 104, "seq": JINGLE},
    {"key": "we-wish-you", "title": "We Wish You a Merry Christmas", "origin": "English traditional",
     "shelf": "christmas", "level": 2, "bpm": 120, "seq": WISH},
    {"key": "deck-the-halls", "title": "Deck the Halls", "origin": "Welsh traditional, 1700s", "shelf": "christmas",
     "level": 2, "bpm": 104, "seq": DECK},
    {"key": "o-christmas-tree", "title": "O Christmas Tree", "origin": "German traditional", "shelf": "christmas",
     "level": 2, "bpm": 96, "seq": TREE},
    {"key": "silent-night", "title": "Silent Night", "origin": "Franz Gruber, 1818", "shelf": "christmas",
     "level": 2, "bpm": 72, "seq": SILENT},
    {"key": "joy-to-the-world", "title": "Joy to the World", "origin": "Lowell Mason, 1839", "shelf": "christmas",
     "level": 3, "bpm": 88, "seq": JOY},
    {"key": "twinkle", "title": "Twinkle, Twinkle, Little Star", "origin": "French traditional, 1761",
     "shelf": "favourites", "level": 1, "bpm": 96, "seq": TWINKLE},
    {"key": "mary", "title": "Mary Had a Little Lamb", "origin": "Traditional, 1830", "shelf": "favourites",
     "level": 1, "bpm": 96, "seq": L.MARY},
    {"key": "london-bridge", "title": "London Bridge", "origin": "English traditional, 1744", "shelf": "favourites",
     "level": 1, "bpm": 100, "seq": LONDON},
    {"key": "ode-to-joy", "title": "Ode to Joy", "origin": "Beethoven, 1824", "shelf": "favourites",
     "level": 1, "bpm": 96, "seq": L.ODE},
    {"key": "row-your-boat", "title": "Row, Row, Row Your Boat", "origin": "Traditional, 1852",
     "shelf": "favourites", "level": 2, "bpm": 96, "seq": ROW},
    {"key": "happy-birthday", "title": "Happy Birthday", "origin": "Mildred and Patty Hill, 1893",
     "shelf": "favourites", "level": 2, "bpm": 100, "seq": BIRTHDAY},
    {"key": "saints", "title": "When the Saints Go Marching In", "origin": "Traditional spiritual",
     "shelf": "favourites", "level": 2, "bpm": 116, "seq": SAINTS},
    {"key": "amazing-grace", "title": "Amazing Grace", "origin": "Traditional, 1829", "shelf": "favourites",
     "level": 2, "bpm": 84, "seq": L.GRACE},
    {"key": "can-can", "title": "Can-Can", "origin": "Jacques Offenbach, 1858", "shelf": "favourites",
     "level": 3, "bpm": 116, "seq": CANCAN},
    {"key": "fur-elise", "title": "Für Elise", "origin": "Beethoven, 1810", "shelf": "favourites",
     "level": 3, "bpm": 76, "seq": L.ELISE},
    {"key": "minuet-in-g", "title": "Minuet in G", "origin": "Christian Petzold, 1725", "shelf": "favourites",
     "level": 3, "bpm": 100, "seq": L.MINUET},
]
SONG_BY_KEY = {s["key"]: s for s in SONGS}


def bar_numbers(seq):
    """The bar number of every note in turn. A short first bar (a pickup) is bar 0, as musicians count."""
    out, bars = [], []
    for bar in str(seq).split("|"):
        toks = [t.partition(":") for t in bar.split()]
        bars.append((sum(float(b or 1) for _n, _c, b in toks), len([1 for n, _c, _b in toks if n not in ("r", "_", "-")])))
    first = 0 if len(bars) > 1 and bars[0][0] < bars[1][0] - 0.01 else 1
    for i, (_beats, n) in enumerate(bars):
        out += [first + i] * n
    return out


def phrases(seq):
    """The melody cut into phrases for Learn: whole bars, at least 2 bars and 6 notes each (12 notes at most)."""
    out, cur, bars = [], [], 0
    for bar in str(seq).split("|"):
        notes = [t.partition(":")[0] for t in bar.split() if t.partition(":")[0] not in ("r", "_", "-")]
        if not notes:
            continue
        cur += notes
        bars += 1
        if (bars >= 2 and len(cur) >= 6) or len(cur) >= 12:
            out.append(cur)
            cur, bars = [], 0
    if cur:
        if out and len(cur) < 4:
            out[-1] += cur
        else:
            out.append(cur)
    return out


def build(name, seq, left, bpm, lv, mode, prefix):
    """One way to play a tune with one or two hands (the Song Shelf's songs and a teacher's own pieces). seq is the right hand,
    left the left hand ("" = melody only). None when that way needs a hand the tune doesn't have."""
    if mode not in MODES or (not left and mode not in ONE_HAND):
        return None
    if mode == "learn":
        ph, at, steps, n = phrases(seq), bar_numbers(seq), [], 0
        for i, p in enumerate(ph):  # where a teacher's piece has a chord, Learn waits for its top note
            st = L.notes("Phrase %d of %d: follow the glowing keys" % (i + 1, len(ph)), [x.split("+")[-1] for x in p], show="keys")
            st["bars"] = at[n:n + len(p)]
            n += len(p)
            steps.append(st)
        intro = "Phrase by phrase. Each key glows and waits for you, so take your time."
        if "+" in seq:
            intro += " Where the tune has a chord, this shows its top note; the other ways to play have all of it."
    elif mode == "practice":
        steps = [L.rush(name + " at 70% speed", seq, bpm=int(round(bpm * PRACTICE_SPEED)), hint=True)]
        intro = "The notes fall slower, with their names on them. Land each one on the line."
    elif mode == "perform":
        steps = [L.rush(name, seq, bpm=bpm, hint=lv < 3)]
        intro = "The real tempo. Play it the way it goes."
    else:
        slow = int(round(bpm * HAND_SPEED))
        if mode == "right":
            steps = [dict(L.rush("Right hand. The app plays the left", seq, bpm=slow, hint=True), back=left, hand="r")]
            intro = "You play the tune, the app plays the left hand under it."
        elif mode == "left":
            steps = [dict(L.rush("Left hand. The app plays the tune", left, bpm=slow, hint=True), back=seq, hand="l")]
            intro = "You play the left hand, the app plays the tune above it."
        else:
            steps = [dict(L.rush("Both hands together", seq, bpm=slow, hint=True), lh=left, split=split_at(seq, left), hand="r")]
            intro = "Both hands, at 70% speed. Blue notes are your left hand."
    return {"key": "%s-%s" % (prefix, mode), "name": name,
            "data": {"intro": intro, "steps": steps, "pass": PASS[mode], "two": L.DEFAULT_TWO,
                     "three": L.DEFAULT_THREE, "codex": [], "cards": {}, "trial": False}}


def split_at(right, left):
    """The key where the right hand's side starts (a MIDI number): halfway between the highest left and the lowest right note."""
    r = [n for e in (M.parse_seq(right) or ([], 0))[0] for n in e["notes"]]
    lf = [n for e in (M.parse_seq(left) or ([], 0))[0] for n in e["notes"]]
    if not r or not lf:
        return 60
    return min(r) if max(lf) >= min(r) else (max(lf) + min(r) + 1) // 2


def level(key, mode):
    """A Song Shelf level, shaped like Levels.daily(): {key, name, data}. None for an unknown song or mode."""
    s = SONG_BY_KEY.get(key)
    if s is None or mode not in MODES:
        return None
    return build(s["title"], s["seq"], Hands.left(key), s["bpm"], s["level"], mode, "song-" + key)


def public():
    """The shelf the browser gets: every song with its levels (the engine plays these exact levels)."""
    out = []
    for s in SONGS:
        parsed = M.parse_seq(s["seq"])
        beats = parsed[1] if parsed else 0
        out.append({"key": s["key"], "title": s["title"], "origin": s["origin"], "shelf": s["shelf"],
                    "level": s["level"], "bpm": s["bpm"], "seq": s["seq"], "left": Hands.left(s["key"]),
                    "split": split_at(s["seq"], Hands.left(s["key"])), "notes": len(parsed[0]) if parsed else 0,
                    "seconds": int(round(beats * 60.0 / s["bpm"])),
                    "modes": {m: level(s["key"], m) for m in MODES}})
    return {"shelves": [{"key": k, "name": n} for k, n in SHELVES], "songs": out}
