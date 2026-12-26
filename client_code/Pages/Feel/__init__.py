import json

from anvil import *
import anvil.js
from anvil.js import window

from ._anvil_designer import FeelTemplate
from ... import dr, feel, game, state


def _loose(x):
    """Hide a JS HTMLCollection's type from the validator."""
    return x


class Feel(FeelTemplate):
    """#feel: loud and soft, growing, an accent, short and long (measured), and pictures like "a storm" (described, never marked).
    The rules and words are in feel.py; dr-rec.js DR.Feel listens and draws. Keys that don't send loudness get the length
    exercises instead of a wrong score."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.heading(self.title_label, 1)
        game.ensure()
        self._api = None
        self._mood = False
        self._secs = 0.0
        self._loud = dr.midi()["status"] == "on" or dr.touch()
        self.lede_label.text = ("The same notes can whisper or shout. Loudness needs a MIDI keyboard, or the keys on this screen: press lower on a key for louder."
                                if not self._loud else "The same notes can whisper or shout. Here the keys aren't the task, the sound is.")
        self._it: dict = next((t for t in feel.TASKS + feel.MOODS if args and t["key"] == args[0]), feel.TASKS[0])
        for box, items in (("tasks", feel.TASKS), ("moods", feel.MOODS)):
            for t in items:
                b = window.document.createElement("button")
                b.setAttribute("type", "button")
                b.textContent = str(t["name"])
                b.setAttribute("data-k", str(t["key"]))
                b.addEventListener("click", anvil.js.report_exceptions(self._pick))
                self.dom_nodes[box].appendChild(b)

    @handle("", "show")
    def form_show(self, **event_args):
        dr.ambient(False)
        if self._api is None:
            opts = dr.js({"skin": "classic"})
            opts.task = feel.play_task(self._it)
            opts.onDone = anvil.js.report_exceptions(self._done)
            self._api = window.DR.Feel(self.dom_nodes["host"], opts)
        self._draw()

    def _draw(self):
        it = self._it
        self._mood = "want" in it
        for box in ("tasks", "moods"):
            for b in _loose(self.dom_nodes[box].children):
                on = str(b.getAttribute("data-k")) == it["key"]
                b.classList.toggle("on", on)
                b.setAttribute("aria-pressed", "true" if on else "false")
        self.name_label.text = it["name"]
        self.ask_label.text = it["picture"] + " Play it for a few seconds, any keys you like. There is no wrong answer." if self._mood else it["ask"]
        self.hear_button.visible = not self._mood
        self.said_box.visible = self.done_button.visible = False
        self.go_button.text = "Start"
        self.go_button.visible = True

    def _pick(self, event):
        k = str(event.currentTarget.getAttribute("data-k"))
        self._it: dict = next(t for t in feel.TASKS + feel.MOODS if t["key"] == k)
        self._draw()
        if self._api is not None:
            self._api.start(json.dumps({x: self._it.get(x) for x in ("key", "by", "notes", "shape")}))
            self._live()

    def _live(self):
        self.go_button.visible = False
        self.done_button.visible = self._mood
        self.said_box.visible = False

    @handle("go_button", "click")
    def go_button_click(self, **event_args):
        if self._api is not None:
            self._api.start(json.dumps({x: self._it.get(x) for x in ("key", "by", "notes", "shape")}))
            self._live()

    @handle("done_button", "click")
    def done_button_click(self, **event_args):
        if self._api is not None:
            self._api.done()

    @handle("hear_button", "click")
    def hear_button_click(self, **event_args):
        if self._api is not None:
            self._api.hear()

    def _done(self, text, *args):
        r = json.loads(str(text))
        self.go_button.text, self.go_button.visible, self.done_button.visible = "Again", True, False
        self.said_box.visible = True
        if r["m"]["n"] < 3:
            self.said_title.text = "Play a little more"
            self.said_panel.items = [{"icon": "🎹", "text": "Three notes at least, then there is something to hear."}]
            return
        self._secs += r["ev"][-1][0] / 1000.0
        if self._mood:
            title, lines = feel.say(self._it, r)
            icon = "💬"
        else:
            title, lines, good = feel.judge(self._it, r)
            icon = "✨" if good else "👂"
            if good:
                dr.sfx("star")
        self.said_title.text = title
        self.said_panel.items = [{"icon": icon, "text": x} for x in lines]

    def leave(self):
        if self._api is not None:
            self._api.destroy()
            self._api = None
        if self._secs >= 30:
            game.log_practice(self._secs, "room")
