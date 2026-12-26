# Hands — Server Module (no callables). A simple left hand for every song on the Song Shelf.
#
# Each song has a chord line ("C:4 | F:2 C:2 | ..."; the same beats as the melody) and a style. left(key) writes it out in
# Music.parse_seq format. Voicings are fixed shapes under one hand (a ninth at most), so nothing has to be stretched.
#   hold   the chord is held          waltz  low note, then the rest of the chord on beats 2 and 3
#   march  low note and upper notes in turn, a beat each      own  written out note by note (Minuet and Für Elise)
# "high" shapes sit from C3 to B3, "low" shapes from D2 to E3 (for tunes that go below middle C).
# tools/testing/test_songs.py checks every note against its chord, the span, and that the hands never cross.
from . import Levels as L

HIGH = {"C": "C3 E3 G3", "F": "C3 F3 A3", "G": "D3 G3", "G7": "D3 F3 G3", "D": "D3 F#3 A3", "Am": "C3 E3 A3", "Dm": "D3 F3 A3"}
LOW = {"C": "C3 E3", "F": "F2 C3", "G": "G2 D3", "D": "D2 A2", "Am": "A2 E3", "Dm": "D2 A2", "E": "E2 B2"}

# key: (style, shapes, chord line)
LEFT = {
    "jingle-bells": ("hold", HIGH, "C:4 | C:4 | C:4 | C:4 | F:4 | C:4 | D:4 | G:4 | C:4 | C:4 | C:4 | C:4 | F:4 | C:4 | G7:4 | C:4"),
    "we-wish-you": ("waltz", LOW, "r:1 | C:3 | F:3 | D:3 | G:3 | C:3 | Am:3 | Dm:2 G:1 | C:2"),
    "deck-the-halls": ("hold", HIGH, "C:4 | C:4 | G:2 C:2 | C:1 G:1 C:2 | C:4 | C:4 | G:2 C:2 | C:1 G:1 C:2 | G7:4 | C:3 G:1 | "
                       "C:2 F:2 | G:1 D:1 G:2 | C:4 | C:4 | F:2 C:2 | C:1 G:1 C:2"),
    "o-christmas-tree": ("hold", LOW, "r:0.5 | C:2 G:1 | C:3 | Dm:2 G:1 | C:3 | C:1 F:2 | G:3 | G:3 | C:3 | C:2 G:1 | C:3 | "
                         "Dm:2 G:1 | C:2.5"),
    "silent-night": ("waltz", HIGH, "C:3 | C:3 | C:3 | C:3 | G:3 | G:3 | C:3 | C:3 | F:3 | F:3 | C:3 | C:3 | F:3 | F:3 | C:3 | C:3 | "
                     "G:3 | G:3 | C:3 | C:3 | C:3 | G7:3 | C:3"),
    "joy-to-the-world": ("hold", HIGH, "C:2 | C:2 | C:1 G:1 | C:2 | F:2 | G:2 | C:2 | C:2 | C:2 | C:2 | C:2 | C:2 | C:2 | C:2 | "
                         "G:2 | G:2 | C:2 | C:2 | C:1 G:1 | C:2"),
    "twinkle": ("hold", HIGH, "C:4 | F:2 C:2 | F:2 C:2 | G:2 C:2 | C:2 F:2 | C:2 G:2 | C:2 F:2 | C:2 G:2 | C:4 | F:2 C:2 | "
                "F:2 C:2 | G:2 C:2"),
    "mary": ("hold", HIGH, "C:4 | C:4 | G:4 | C:4 | C:4 | C:4 | G:4 | C:4"),
    "london-bridge": ("hold", HIGH, "C:4 | C:4 | G:4 | C:4 | C:4 | C:4 | G:4 | C:4"),
    "ode-to-joy": ("hold", HIGH, "C:4 | G:4 | C:4 | C:2 G:2 | C:4 | G:4 | C:4 | G:2 C:2"),
    "row-your-boat": ("hold", HIGH, "C:3 | C:3 | C:3 | C:3 | C:3 | C:3 | G:1.5 C:1.5 | C:3"),
    "happy-birthday": ("waltz", LOW, "r:1 | C:3 | G:3 | G:3 | C:3 | C:3 | F:3 | C:2 G:1 | C:3"),
    "saints": ("march", HIGH, "C:4 | C:4 | C:4 | C:4 | C:4 | C:4 | C:4 | G:4 | C:4 | C:4 | C:4 | F:4 | F:4 | C:4 | C:2 G:2 | C:4"),
    "amazing-grace": ("hold", LOW, "r:1 | C:3 | C:3 | F:3 | C:3 | C:3 | C:2 D:1 | G:3"),
    "can-can": ("march", HIGH, "C:2 G:2 | C:4 | G:4 | C:4 | C:2 G:2 | C:4 | G:4 | C:1 G:1 C:2"),
}
# Written out: the Minuet's own left hand (Petzold's notebook version), and Beethoven's broken chords in one position.
OWN = {
    "minuet-in-g": ("G3+B3+D4:2 A3 | B3:3 | C4:3 | B3:3", "G:3 | G:3 | C:3 | G:3"),
    "fur-elise": ("r:4 | A2:0.5 C3:0.5 E3:0.5 r:1.5 | E2:0.5 B2:0.5 E3:0.5 r:1.5 | A2:0.5 C3:0.5 E3:0.5 r:0.5",
                  "r:4 | Am:3 | E:3 | Am:2"),
}


def _shape(notes, style, beats):
    low, up = notes[0], "+".join(notes[1:])
    whole = beats == int(beats) and beats >= 2
    if style == "waltz" and whole:
        return " ".join([low] + [up] * (int(beats) - 1))
    if style == "march" and whole:
        return " ".join((low, up)[i % 2] for i in range(int(beats)))
    return "%s:%g" % ("+".join(notes), beats)


def left(key):
    """The left hand as a note sequence, or "" when the song has none."""
    if key in OWN:
        return OWN[key][0]
    if key not in LEFT:
        return ""
    style, shapes, line = LEFT[key]
    out = []
    for tok in line.split():
        name, _, beats = tok.partition(":")
        out.append(tok if name in ("|", "r") else _shape(shapes[name].split(), style, float(beats)))
    return " ".join(out)


def chord_line(key):
    return OWN[key][1] if key in OWN else LEFT[key][2]
