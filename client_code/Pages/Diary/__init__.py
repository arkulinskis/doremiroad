import json

import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import DiaryTemplate
from ... import diary, dr, game, state, studio


class Diary(DiaryTemplate):
    """#diary: record the keys (notes, kept on this device) or a real piano (sound, for the teacher's studio only), listen,
    keep, send. One recording can travel inside the weekly report's link."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.heading(self.title_label, 1)
        game.ensure()
        self.rec.max_s = 60
        self.mine_panel.add_event_handler("x-delete", self._delete_mine)
        self.mine_panel.add_event_handler("x-link", self._link)
        self.sent_panel.add_event_handler("x-delete", self._delete_sent)
        state.set_control_attr(self.what_box, "maxlength", "70")
        state.set_control_attr(self.text_box, "maxlength", "200")
        self.keep_box.visible = False
        last = getattr(window.DR, "lastTake", None)
        self._last = json.loads(str(last)) if last else None
        self.last_box.visible = bool(self._last)
        if self._last:
            self.last_label.text = "You just played %s." % self._last["what"]
        self._name = studio.joined()
        self.send_button.text = "Send to %s" % self._name
        self._draw()
        self._sent((studio.mine() or {}).get("diary"))

    def _draw(self):
        e = diary.entries()
        self.mine_panel.items = [{"i": i, "e": x} for i, x in enumerate(e)]
        self.mine_empty.visible = not e

    def _sent(self, rows):
        if self._name and rows is None:
            r = studio.sync(quiet=True)
            rows = (r or {}).get("diary")
        self.sent_box.visible = bool(rows)
        self.sent_panel.items = [{"d": d} for d in rows or []]

    @handle("last_button", "click")
    def last_button_click(self, **event_args):
        if self._last:
            self.rec.use(self._last["ev"])
            self.what_box.text = self._last["what"]
            self.last_box.visible = False

    @handle("rec", "changed")
    def rec_changed(self, **event_args):
        ready = self.rec.has_take()
        self.keep_box.visible = ready
        if ready:
            t = self.rec.take() or {}
            sound = t.get("kind") == "audio"
            self.keep_button.visible = not sound
            self.send_button.visible = bool(self._name)
            self.keep_label.text = ("Sound isn't kept on this device: send it to your teacher, or record the keys instead." if sound and self._name
                                    else "Sound can only go to a teacher's studio you have joined. Recordings of the keys can be kept here." if sound else "")

    @handle("keep_button", "click")
    def keep_button_click(self, **event_args):
        t = self.rec.take()
        if t and t["kind"] == "notes":
            diary.add(self.text_box.text, self.what_box.text, t["ev"])
            dr.sfx("page")
            self._clear()
            self._draw()

    @handle("send_button", "click")
    def send_button_click(self, **event_args):
        t = self.rec.take()
        if not t:
            return
        r = state.call("diary_send", studio.token() or None, self.text_box.text or "", self.what_box.text or "", t["kind"], t["ev"], t["media"])
        if r:
            state.toast("Sent to %s." % self._name, "ok")
            self._clear()
            self._sent(r["diary"])

    def _clear(self):
        self.rec.clear()
        self.what_box.text = self.text_box.text = ""
        self.keep_box.visible = False

    def _delete_mine(self, key, **event_args):
        diary.remove(key)
        self._draw()

    def _link(self, i, on, **event_args):
        diary.set_in_link(i if on else None)
        self._draw()

    def _delete_sent(self, key, **event_args):
        r = state.call("diary_delete", key, studio.token() or None)
        if r:
            self._sent(r["diary"])

    @handle("", "show")
    def form_show(self, **event_args):
        dr.ambient(False)

    def leave(self):
        self.rec.stop()
