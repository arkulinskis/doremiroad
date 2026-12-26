import json

from anvil import *
import anvil.js
from anvil.js import window

from ._anvil_designer import RecorderTemplate
from ... import dr, state


class Recorder(RecorderTemplate):
    """Make one recording: the keys as notes (exact and tiny), or a real piano as sound. Nothing starts without a click, nothing
    is sent from here. take() gives {"kind", "ev", "media", "seconds"} or None."""

    def __init__(self, **properties):
        self._api = None
        self._s: dict = {}
        self.max_s = 60
        self.allow_mic = True
        super().__init__(**properties)
        state.live(self.info_label)
        self._draw()

    @handle("", "show")
    def form_show(self, **event_args):
        if self._api is not None:
            return
        opts = dr.js({"max": self.max_s})
        opts.onChange = anvil.js.report_exceptions(self._changed)
        opts.onEnd = anvil.js.report_exceptions(self._ended)
        self._api = window.DR.Rec(anvil.js.get_dom_node(self), opts)
        self.mic_button.visible = self.allow_mic
        self._draw()

    def use(self, ev):
        """Start from a run that was just played (DR.lastTake)."""
        if self._api is not None and ev:
            self._api.use(json.dumps(ev))

    def _changed(self, text, *args):
        old = (self._s.get("mode"), self._s.get("kind"), self._s.get("wait"))
        self._s = json.loads(str(text))
        self._draw()
        if old != (self._s.get("mode"), self._s.get("kind"), self._s.get("wait")):
            self.raise_event("changed")

    def _ended(self, *args):
        self.play_button.text = "▶ Listen"

    def _draw(self):
        s = self._s
        mode, kind = s.get("mode"), s.get("kind")
        self.start_box.visible = not mode and not kind
        self.live_box.visible = bool(mode)
        self.done_box.visible = bool(kind) and not mode
        sec = int((s.get("ms") or 0) / 1000)
        if s.get("error"):
            t = s["error"]
        elif mode == "keys":
            t = "Play. The recording starts with your first note." if s.get("wait") else "Recording the keys: %d of %d seconds" % (sec, self.max_s)
        elif mode == "mic":
            t = "Recording sound: %d of %d seconds" % (sec, self.max_s)
        elif kind == "notes":
            t = "%d notes, %d seconds" % (s.get("notes") or 0, sec)
        elif kind == "audio":
            t = "Sound, %d seconds" % sec
        else:
            t = "Up to %d seconds. Only you hear it until you send it." % self.max_s
        if self.info_label.text != t:
            self.info_label.text = t

    def has_take(self):
        return bool(self._s.get("kind")) and not self._s.get("mode")

    def take(self):
        if self._api is None or not self.has_take():
            return None
        t = json.loads(str(self._api.take()))
        out = {"kind": t["kind"], "ev": t.get("ev"), "media": None, "seconds": t["ms"] / 1000.0}
        if t["kind"] == "audio":
            out["media"] = anvil.js.to_media(self._api.blob())
        return out

    @handle("keys_button", "click")
    def keys_button_click(self, **event_args):
        if self._api is not None:
            self._api.keys()

    @handle("mic_button", "click")
    def mic_button_click(self, **event_args):
        if self._api is not None:
            self._api.mic()

    @handle("stop_button", "click")
    def stop_button_click(self, **event_args):
        if self._api is not None:
            self._api.stop()

    @handle("play_button", "click")
    def play_button_click(self, **event_args):
        if self._api is not None:
            self.play_button.text = "■ Stop" if self._api.play() else "▶ Listen"

    @handle("again_button", "click")
    def again_button_click(self, **event_args):
        self.clear()

    def clear(self):
        if self._api is not None:
            self._api.clear()
        self.play_button.text = "▶ Listen"

    def stop(self):
        if self._api is not None:
            try:
                self._api.destroy()
            except Exception:
                pass
            self._api = None
            self._s = {}

    @handle("", "hide")
    def form_hide(self, **event_args):
        self.stop()
