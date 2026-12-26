import json

from anvil import *
import anvil.js
from anvil.js import window

from ._anvil_designer import KnowledgeMapTemplate
from ... import dr

FLAT = "dr.map.flat"   # this player prefers the flat map


def _loose(x):
    """Hide a JS NodeList's type from the validator (its stubs lack item())."""
    return x


class KnowledgeMap(KnowledgeMapTemplate):
    """The Realm of Harmony: in 3D (dr-road.js DR.Road3D.realm, cleared provinces stand up in the banner's colour) or as the flat
    chart (SVG from dr-art.js), and always as a row of plain buttons. draw() redraws, select() moves the highlight. The flat chart is
    also what shows until the 3D map is ready, and for good where the browser has no WebGL."""

    def __init__(self, **properties):
        self._realm = None
        self._data = None
        self._shown = False
        self._flat = bool(dr.store_get(FLAT, False))
        super().__init__(**properties)

    def draw(self, journey, opts):
        self.dom_nodes["flat"].innerHTML = dr.art_map(journey, opts)
        svg = self.dom_nodes["flat"].querySelector("svg")
        if svg:
            svg.setAttribute("role", "group")
            svg.setAttribute("aria-label", "The knowledge map: pick a territory")
        un, cl = set(opts["unlocked"]), opts["cleared"]
        ts: list = []
        html = ""
        for i, t in enumerate(journey):
            keys = [l["key"] for l in t["levels"]]
            is_open = any(k in un for k in keys)
            ts.append({"key": t["key"], "name": t["name"], "color": t["color"], "x": t["x"], "y": t["y"], "open": is_open,
                       "conq": t["key"] in opts["conquered"], "mast": t["key"] in opts["mastered"], "stars": [int(cl.get(k) or 0) for k in keys]})
            html += '<button type="button" data-t="%s" class="%s">%d. %s</button>' % (window.DR.esc(t["key"]), "" if is_open else "locked", i + 1, window.DR.esc(t["name"]))
        self.dom_nodes["list"].innerHTML = html
        self._data = {"ts": ts, "current": opts["current"], "selected": opts["selected"], "banner": opts["banner"]}
        self._mark(opts["selected"])
        self._mount()

    def _mount(self):
        """The 3D map needs its data (draw) and a place on the page (show), in either order."""
        self.stop()
        self.view_button.text = "Show it in 3D" if self._flat else "Show the flat map"
        self.dom_nodes["root"].classList.toggle("drn-flat", self._flat)
        if self._shown and self._data and not self._flat and getattr(window, "ND", None):
            opts = window.Object()
            opts.onPick = anvil.js.report_exceptions(lambda key, *a: self.raise_event("pick", key=str(key)))
            self._realm = window.DR.Road3D.realm(self.dom_nodes["stage"], json.dumps(self._data), opts)

    @handle("", "show")
    def form_show(self, **event_args):
        self._shown = True
        self._mount()

    @handle("", "hide")
    def form_hide(self, **event_args):
        self._shown = False
        self.stop()

    def stop(self):
        if self._realm is not None:
            self._realm.stop()
            self._realm = None

    @handle("view_button", "click")
    def view_button_click(self, **event_args):
        self._flat = not self._flat
        dr.store_set(FLAT, self._flat)
        self._mount()

    def _mark(self, key):
        for sel, name in ((".m-terr", "sel"), (".drn-list button", "on")):
            nodes = _loose(self.dom_nodes["root"].querySelectorAll(sel))
            for i in range(nodes.length):
                n = nodes.item(i)
                on = n.getAttribute("data-t") == key
                n.classList.toggle(name, on)
                if name == "on":
                    n.setAttribute("aria-pressed", "true" if on else "false")

    def select(self, key):
        self._mark(key)
        if self._data:
            self._data["selected"] = key
        if self._realm is not None:
            self._realm.select(key)

    def host_click(self, event):
        g = event.target.closest("[data-t]")
        if g:
            self.raise_event("pick", key=str(g.getAttribute("data-t")))

    def host_key(self, event):
        if getattr(event, "key", None) == "Enter" or getattr(event, "key", None) == " ":
            g = event.target.closest(".m-terr")
            if g:
                event.preventDefault()
                self.raise_event("pick", key=str(g.getAttribute("data-t")))
