import json

from anvil import *
import anvil.js
from anvil.js import window

from ._anvil_designer import TitleSceneTemplate


class TitleScene(TitleSceneTemplate):
    """The title screen: a 3D keyboard whose notes build the road (dr-road.js DR.Road3D.hero). play_tune(...) gives it a short
    tune; raises "played" when the last note is in. It stops when the page goes away."""

    def __init__(self, **properties):
        self._road = None
        self._tune = None
        super().__init__(**properties)

    def play_tune(self, title, notes, words):
        self._tune = {"title": title, "notes": notes, "words": words}

    @handle("", "show")
    def form_show(self, **event_args):
        if self._road is None and self._tune:
            opts = window.Object()
            opts.onDone = anvil.js.report_exceptions(lambda *a: self.raise_event("played"))
            self._road = window.DR.Road3D.hero(self.dom_nodes["host"], json.dumps(self._tune), opts)

    @handle("", "hide")
    def form_hide(self, **event_args):
        self.stop()

    def stop(self):
        if self._road is not None:
            try:
                self._road.stop()
            except Exception:
                pass
            self._road = None
