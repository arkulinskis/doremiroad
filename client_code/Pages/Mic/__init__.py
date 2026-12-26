from anvil import *
from anvil.js import window

from ._anvil_designer import MicTemplate
from ... import dr, game, state


class Mic(MicTemplate):
    """#mic: hear a real piano. Choose silence or headphones, start on a click, watch which note is heard. Listening goes on when
    you open a song from here and ends when you go anywhere that doesn't play (router.show)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        game.ensure()
        self._how = dr.store_get("dr.mic", None) or "quiet"
        self._timer = None
        self._off = None
        self.error_label.visible = False
        state.live(self.note_label)
        if not dr.ear_available():
            self._error("This browser has no microphone for web pages.")
            self.go_button.enabled = False
        self._draw()

    def _error(self, text):
        self.error_label.text = text
        self.error_label.visible = bool(text)

    def _draw(self):
        for v, el in (("quiet", self.quiet_b), ("phones", self.phones_b)):
            el.classes["on"] = self._how == v
        self.how_label.text = ("Notes, backing and clicks are off while it listens. You hear only your piano." if self._how == "quiet"
                               else "The other hand and the metronome play in your headphones. Without them the app would score its own sound.")
        on = dr.ear_on()
        self.go_button.visible, self.stop_button.visible = not on, on
        self.next_box.visible = on

    def how_click(self, event):
        self._how = str(event.currentTarget.getAttribute("data-v"))
        dr.store_set("dr.mic", self._how)
        if dr.ear_on():
            self._start()
        self._draw()

    def _start(self):
        self._error("")
        dr.ear_start(self._how == "phones", self._started)

    def _started(self, ok, error):
        if not ok:
            self._error(error)
        self._draw()

    @handle("go_button", "click")
    def go_button_click(self, **event_args):
        self._start()

    @handle("stop_button", "click")
    def stop_button_click(self, **event_args):
        dr.ear_stop()
        self._draw()

    def _tick(self, *args):
        ear = window.DR.Ear
        lvl = min(100, int(320 * float(ear.level or 0))) if ear.on else 0
        self.dom_nodes["level"].style.width = "%d%%" % lvl

    def _heard(self, kind, m=0, vel=0, src="", *args):
        if kind == "on" and src == "mic":
            name = str(window.DR.Music.nameOf(m))
            self.note_label.text = name
            self.hint_label.text = "That was %s. Play the next one." % name

    @handle("", "show")
    def form_show(self, **event_args):
        dr.ambient(False)
        self.keys.practice({"show": "none", "key": "C", "chord": "C", "bpm": 90, "lo": 48}, lambda *a: None, lambda *a: None, lambda *a: None)
        self._off = dr.on_input(dr.report(self._heard))
        self._timer = window.setInterval(dr.report(self._tick), 120)

    def leave(self):
        self.keys.stop()
        if self._off is not None:
            self._off()
            self._off = None
        if self._timer is not None:
            window.clearInterval(self._timer)
            self._timer = None
