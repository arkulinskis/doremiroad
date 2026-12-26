from anvil import *

from ._anvil_designer import RecItemTemplate
from ... import state


class RecItem(RecItemTemplate):
    """One piece of a recital. item = {"i", "x": {id, nick, title, kind, seconds, shown}, "own", "key": the audience's key}.
    The owner's buttons raise x-do (id, what) on the panel."""

    def __init__(self, **properties):
        super().__init__(**properties)
        x = self.item["x"]
        self.dom_nodes["no"].textContent = str(self.item["i"] + 1)
        self.title_label.text = x["title"]
        self.sub_label.text = "%s · %d s%s" % (x["nick"], round(x["seconds"] or 0), "" if x["kind"] == "notes" else " · real piano")
        self.player.label("%s, played by %s" % (x["title"], x["nick"]))
        self.player.later(lambda: state.call("recital_hear", x["id"], self.item.get("key")))
        self.own_box.visible = bool(self.item.get("own"))
        self.shown_box.checked = bool(x.get("shown"))
        for b, t in ((self.up_button, "Move up"), (self.down_button, "Move down"), (self.delete_button, "Delete")):
            state.set_control_attr(b, "aria-label", "%s: %s, %s" % (t, x["title"], x["nick"]))

    def _do(self, what):
        self.parent.raise_event("x-do", iid=self.item["x"]["id"], what=what)

    @handle("shown_box", "change")
    def shown_box_change(self, **event_args):
        self._do("show" if self.shown_box.checked else "hide")

    @handle("up_button", "click")
    def up_button_click(self, **event_args):
        self._do("up")

    @handle("down_button", "click")
    def down_button_click(self, **event_args):
        self._do("down")

    @handle("delete_button", "click")
    def delete_button_click(self, **event_args):
        if confirm("Delete this recording? It can't be brought back."):
            self._do("delete")
