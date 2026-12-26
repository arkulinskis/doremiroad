"""The practice diary on this device: short recordings made of notes, with a line of text (localStorage dr.diary).

    entries() / add(text, what, ev) / remove(i)      newest first, at most KEEP
    in_link() / set_in_link(i or None)               the one recording that travels inside the weekly report's link
Sound recordings aren't kept here: they are large, and go to a teacher's studio or nowhere (Pages/Diary).
"""
from . import dr

STORE = "dr.diary"
KEEP = 12
LINK_NOTES = 220   # a link should still fit in a message


def entries():
    e = dr.store_get(STORE, None)
    return [x for x in e if isinstance(x, dict) and isinstance(x.get("a"), list)] if isinstance(e, list) else []


def _save(e):
    dr.store_set(STORE, e[:KEEP])


def add(text, what, ev):
    a = dr.pack(ev)
    _save([{"d": dr.today(), "n": (text or "").strip()[:200], "w": (what or "")[:70], "a": a, "link": False}] + entries())


def remove(i):
    e = entries()
    if 0 <= i < len(e):
        e.pop(i)
    _save(e)


def fits(x):
    return len(x["a"]) // 4 <= LINK_NOTES


def set_in_link(i):
    e = entries()
    for k, x in enumerate(e):
        x["link"] = k == i
    _save(e)


def for_link():
    """What the weekly report carries: {"a": the notes, "w": what it is} or {}."""
    for x in entries():
        if x.get("link") and fits(x):
            return {"a": x["a"], "w": x.get("w") or x.get("n") or "A recording"}
    return {}
