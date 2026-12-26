from anvil import *

from ._anvil_designer import GiveTaskTemplate
from ... import dr, game, homework, state


class GiveTask(GiveTaskTemplate):
    """Pick one task for a student. Closes with {"task", "due", "note"} or None. pieces = the teacher's shared pieces."""

    def __init__(self, nick="", pieces=(), **properties):
        super().__init__(**properties)
        self._pieces = list(pieces)
        self._kind = "song"
        self.title_label.text = "Homework for %s" % nick
        state.heading(self.title_label, 2)
        for d, t in ((self.item_drop, "What"), (self.mode_drop, "How"), (self.due_drop, "Due")):
            state.set_control_attr(d, "aria-label", t)
        state.set_control_attr(self.note_box, "maxlength", "200")
        today = dr.today()
        self.due_drop.items = [("%s (in %d day%s)" % (homework.nice_date(homework.add_days(today, n)), n, "" if n == 1 else "s"), n) for n in (1, 2, 3, 5, 7, 10, 14)]
        self.due_drop.selected_value = 7
        self.k_piece.visible = bool(self._pieces)
        self._draw()

    def _draw(self):
        for v, el in (("song", self.k_song), ("piece", self.k_piece), ("level", self.k_level), ("daily", self.k_daily)):
            el.classes["on"] = self._kind == v
        self.item_field.visible = self._kind != "daily"
        self.mode_field.visible = self._kind in ("song", "piece")
        if self._kind == "song":
            self.item_drop.items = [(s["title"], s["key"]) for s in game.S["songs"]["songs"]]
        elif self._kind == "piece":
            self.item_drop.items = [(p["title"], p["key"]) for p in self._pieces]
        elif self._kind == "level":
            self.item_drop.items = [("%s · %s" % (x["t"]["name"], x["l"]["name"]), x["l"]["key"]) for x in game.all_levels()]
        self._modes()

    def _modes(self):
        one = self._kind == "piece" and next((p["hands"] for p in self._pieces if p["key"] == self.item_drop.selected_value), 2) == 1
        self.mode_drop.items = [("%s %s (%s)" % (game.SONG_MODE_ICONS[m], game.SONG_MODE_NAMES[m], game.SONG_MODE_SUBS[m]), m)
                                for m in game.SONG_MODES if not one or m in ("learn", "practice", "perform")]
        self.mode_drop.selected_value = "practice"

    def kind_click(self, event):
        self._kind = str(event.currentTarget.getAttribute("data-v"))
        self._draw()

    @handle("item_drop", "change")
    def item_drop_change(self, **event_args):
        if self._kind == "piece":
            self._modes()

    @handle("give_button", "click")
    def give_button_click(self, **event_args):
        k, i, m = self._kind, self.item_drop.selected_value, self.mode_drop.selected_value
        t = "d" if k == "daily" else "l:%s" % i if k == "level" else "%s:%s:%s" % ("s" if k == "song" else "p", i, m)
        self.raise_event("x-close-alert", value={"task": t, "due": self.due_drop.selected_value, "note": (self.note_box.text or "").strip()})

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)
