import anvil.server
from anvil import *

from ._anvil_designer import DiaryRowTemplate
from ... import diary, dr, homework, state, studio


class DiaryRow(DiaryRowTemplate):
    """One recording. item = {"i", "e": an entry of this browser's diary} or {"id", "d": a recording in the studio, "mine"}.
    Raises x-delete (key) and x-link (i, on) on the panel."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        if it.get("e"):
            e = it["e"]
            title, when = e.get("w") or "A recording", homework.nice_date(e["d"])
            text = e.get("n") or ""
            ev = dr.unpack(e["a"])
            self.player.later(lambda: {"kind": "notes", "ev": ev} if ev else None)
            self.link_box.visible = True
            self.link_box.checked = bool(e.get("link"))
            self.link_box.enabled = diary.fits(e)
            if not diary.fits(e):
                self.link_box.text = "Too long for a link"
        else:
            d = it["d"]
            title, when, text = d.get("what") or "A recording", state.ago(d["created"]), d.get("text") or ""
            self.link_box.visible = False
            when += " · %d s" % round(d.get("seconds") or 0)
            self.player.later(self._fetch)
        self.title_label.text = title
        self.sub_label.text = when + (" · “%s”" % text if text else "")
        self.player.label("%s, %s" % (title, when))
        self.delete_button.visible = it.get("delete", True)
        state.set_control_attr(self.delete_button, "aria-label", "Delete %s, %s" % (title, when))

    def _fetch(self):
        r = state.call("diary_open", self.item["d"]["id"], studio.token() or None)
        return r

    @handle("link_box", "change")
    def link_box_change(self, **event_args):
        self.parent.raise_event("x-link", i=self.item["i"], on=bool(self.link_box.checked))

    @handle("delete_button", "click")
    def delete_button_click(self, **event_args):
        it = self.item
        self.parent.raise_event("x-delete", key=it["i"] if it.get("e") else it["d"]["id"])
