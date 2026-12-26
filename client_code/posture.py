"""Posture moments: six short looks at how you sit and hold your hands, one drawing each (SVG, drawn here).

    MOMENTS                 [{key, title, do, why, art}]
    due() / seen()          a moment is offered after three runs, then every 20 minutes of a visit; off for good if the player says so
What the text says follows the free guide "The Healthy Pianist" of BAPAM (British Association for Performing Arts Medicine):
neutral wrists, a seat that lets the forearms lie level, short sessions with breaks, and stopping when something hurts. The
drawings keep the wrist straight in line with the forearm. This is general information, not medical advice.
"""
from . import dr

SOURCE = "https://www.bapam.org.uk/?p=59585"
STORE = "dr.posture"   # {"off": True} when the player doesn't want these
_t: dict = {"runs": 0, "last": 0.0, "i": 0}

SKIN, SHIRT, GOLD, KEY, INK = "#e8c39e", "#5b8fd9", "#e2b25a", "#f0e7d3", "#c4bba6"


def _svg(inner, label):
    return ('<svg viewBox="0 0 360 200" role="img" aria-label="%s" class="drq-svg">%s</svg>' % (label, inner))


def _keys(y=146):
    w = "".join('<rect x="%d" y="%d" width="25" height="12" rx="2" fill="%s"/>' % (196 + i * 26, y, KEY) for i in range(6))
    return w + '<rect x="190" y="%d" width="166" height="22" rx="4" fill="#3b2a20"/>' % (y + 12)


def _arm(extra="", bend=0):
    """A forearm, wrist and hand from the side in ONE straight line; the fingers curve down to the keys."""
    return ('<path d="M40 60 Q34 104 62 122" stroke="%s" stroke-width="26" fill="none" stroke-linecap="round"/>'
            '<path d="M62 122 L176 122" stroke="%s" stroke-width="22" stroke-linecap="round"/>'
            '<path d="M168 122 L214 122" stroke="%s" stroke-width="17" stroke-linecap="round"/>'
            '<path d="M212 121 Q238 118 240 141" stroke="%s" stroke-width="9" fill="none" stroke-linecap="round"/>'
            '<path d="M206 124 Q226 126 226 142" stroke="%s" stroke-width="9" fill="none" stroke-linecap="round"/>%s'
            % (SHIRT, SHIRT, SKIN, SKIN, SKIN, extra))


LINE = '<path d="M58 100 L232 100" stroke="%s" stroke-width="2.5" stroke-dasharray="7 6"/>' % GOLD


def _person(bench=138, note=""):
    """From the side: upright, forearm level with the keys, feet flat."""
    s = SHIRT
    return ('<rect x="70" y="%d" width="74" height="9" rx="4" fill="#7a5232"/><path d="M80 %d L76 188 M134 %d L138 188" stroke="#7a5232" stroke-width="6"/>'
            % (bench, bench + 8, bench + 8) +
            '<circle cx="112" cy="34" r="17" fill="%s"/><path d="M96 30 Q100 12 118 16 Q132 20 128 34 Q118 24 96 30" fill="#4a3020"/>' % SKIN +
            '<path d="M108 58 Q102 96 106 %d" stroke="%s" stroke-width="32" stroke-linecap="round" fill="none"/>' % (bench - 14, s) +
            '<path d="M108 %d L186 %d L186 184" stroke="#2c3b63" stroke-width="20" fill="none" stroke-linejoin="round" stroke-linecap="round"/>' % (bench - 8, bench - 6) +
            '<path d="M182 188 L212 188" stroke="#1c1712" stroke-width="11" stroke-linecap="round"/>'
            '<path d="M114 64 L126 108" stroke="%s" stroke-width="15" stroke-linecap="round"/>' % "#4a7cc4" +
            '<path d="M126 108 L196 108" stroke="%s" stroke-width="13" stroke-linecap="round"/>' % "#4a7cc4" +
            '<path d="M194 108 L216 109 Q224 109 226 116" stroke="%s" stroke-width="10" fill="none" stroke-linecap="round" stroke-linejoin="round"/>' % SKIN +
            '<rect x="214" y="118" width="78" height="7" rx="2" fill="%s"/><path d="M214 126 h104 v-54 h-22 v46 h-82z" fill="#3b2a20"/><path d="M304 126 V188" stroke="#3b2a20" stroke-width="12"/>' % KEY + note)


MOMENTS = [
    {"key": "wrist", "title": "One straight line",
     "do": "Let your wrist lie level, in one line with your forearm. No sagging, no high arch, no turning out to the side.",
     "why": "A level wrist lets the arm carry the weight, so the fingers stay free.",
     "art": _svg(_arm(LINE) + _keys(), "A forearm, wrist and hand in one straight line over the keys")},
    {"key": "seat", "title": "Sit so your forearms are level",
     "do": "Raise or lower the seat until your forearms are level with the keys and your shoulders can hang.",
     "why": "Too low and the wrists climb, too high and the back bends. A firm cushion helps small players.",
     "art": _svg(_person() + '<path d="M120 92 L232 92" stroke="%s" stroke-width="2.5" stroke-dasharray="7 6"/>' % GOLD, "A player on a stool, upper body upright, forearm level with the keys")},
    {"key": "feet", "title": "Both feet on something firm",
     "do": "Put both feet flat on the floor. If they don't reach, use a footstool or a solid box.",
     "why": "Dangling feet make the back do the work of the legs.",
     "art": _svg(_person(note='<path d="M172 197 H226" stroke="%s" stroke-width="4" stroke-linecap="round"/>' % GOLD), "A player with both feet flat on the floor")},
    {"key": "round", "title": "Fingers like around a small ball",
     "do": "Let your fingers curve as if they held a small ball, and touch the keys with the soft tips.",
     "why": "Curved fingers reach the black keys without a jump and press with less effort.",
     "art": _svg(_arm('<circle cx="214" cy="146" r="13" fill="none" stroke="%s" stroke-width="2.5" stroke-dasharray="5 5"/>' % GOLD) + _keys(158), "A hand with curved fingers around a dashed ball, wrist straight")},
    {"key": "shoulders", "title": "Drop your shoulders",
     "do": "Breathe in and lift your shoulders to your ears. Breathe out and let them fall. Play from there.",
     "why": "Hard bars creep into the shoulders first, and nobody notices.",
     "art": _svg('<circle cx="180" cy="46" r="24" fill="%s"/><path d="M158 42 Q164 16 186 20 Q206 26 202 44 Q186 32 158 42" fill="#4a3020"/><path d="M180 70 V84" stroke="%s" stroke-width="16"/>'
                 '<path d="M110 118 Q122 92 180 92 Q238 92 250 118 L246 186 H114 Z" fill="%s"/>'
                 '<path d="M88 74 V104 M80 96 L88 106 L96 96 M272 74 V104 M264 96 L272 106 L280 96" stroke="%s" stroke-width="4" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
                 % (SKIN, SKIN, SHIRT, GOLD), "Shoulders sinking down, with two arrows")},
    {"key": "break", "title": "Twenty minutes, then a break",
     "do": "Stand up, shake your hands out, drink something. About ten minutes away from the keys is enough.",
     "why": "Several short sessions do more than a long one, for the hands and for the memory.",
     "art": _svg('<circle cx="180" cy="100" r="70" fill="none" stroke="%s" stroke-opacity=".28" stroke-width="16"/>'
                 '<path d="M180 30 A70 70 0 1 1 119.4 65" fill="none" stroke="%s" stroke-width="16" stroke-linecap="round"/>'
                 '<text x="180" y="98" text-anchor="middle" fill="%s" font-size="34" font-weight="600" font-family="Cormorant Garamond, Georgia, serif">20 min</text>'
                 '<text x="180" y="124" text-anchor="middle" fill="%s" font-size="15" font-family="Inter, sans-serif">then rest</text>' % (INK, GOLD, KEY, INK), "A clock ring: twenty minutes, then rest")},
]


def wanted():
    s = dr.store_get(STORE, None)
    return not (isinstance(s, dict) and s.get("off"))


def set_wanted(on):
    dr.store_set(STORE, {"off": not on})


def count_run():
    _t["runs"] += 1


def due():
    if not wanted():
        return None
    now = dr.now_ms()
    if (_t["last"] and now - _t["last"] >= 20 * 60000) or (not _t["last"] and _t["runs"] >= 3):
        return MOMENTS[_t["i"] % len(MOMENTS)]
    return None


def seen():
    _t["last"] = dr.now_ms()
    _t["i"] += 1
