from anvil import *
from anvil.js import window

from ._anvil_designer import RecitalOwnTemplate
from ... import homework, router, state


class RecitalOwn(RecitalOwnTemplate):
    """A recital for its owner. item = {"r": Recitals._mine()'s recital}. Raises x-own (what, value) on the panel."""

    def __init__(self, **properties):
        super().__init__(**properties)
        r = self.item["r"]
        self._r = r
        self.title_label.text = r["title"]
        state.heading(self.title_label, 2)
        self.sub_label.text = ("%s · open until %s" if r["open"] else "%s · closed after %s, recordings deleted") % (homework.nice_date(r["date"]), homework.nice_date(r["ends"]))
        self.links_box.visible = r["open"]
        self.dom_nodes["see"].setAttribute("href", router.href("recital", "listen", r["listen"]))
        self.items_panel.items = [{"i": i, "x": x, "own": True} for i, x in enumerate(r["items"])]
        self.items_panel.add_event_handler("x-do", self._item)
        self.empty_label.visible = not r["items"] and r["open"]
        self.edit_button.visible = self.new_button.visible = r["open"]

    def _up(self, what, value):
        self.parent.raise_event("x-own", what=what, value=value)

    def _item(self, iid, what, **event_args):
        self._up(what if what != "delete" else "delete_item", iid)

    def _copy(self, page, key, said):
        url = str(window.location.href).split("#")[0] + router.href("recital", page, key)
        try:
            window.navigator.clipboard.writeText(url)
            state.toast(said, "ok")
        except Exception:
            alert(url, title="Copy this link")

    @handle("play_link", "click")
    def play_link_click(self, **event_args):
        self._copy("play", self._r["play"], "Copied. This link is for the players: it can send recordings.")

    @handle("listen_link", "click")
    def listen_link_click(self, **event_args):
        self._copy("listen", self._r["listen"], "Copied. This link only listens: it is for families.")

    @handle("edit_button", "click")
    def edit_button_click(self, **event_args):
        self._up("edit", self._r)

    @handle("new_button", "click")
    def new_button_click(self, **event_args):
        self._up("links", self._r["id"])

    @handle("delete_button", "click")
    def delete_button_click(self, **event_args):
        self._up("delete", self._r["id"])
