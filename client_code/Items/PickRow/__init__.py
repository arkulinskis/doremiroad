from anvil import *

from ._anvil_designer import PickRowTemplate
from ... import state


class PickRow(PickRowTemplate):
    """One line with a link. item = {icon, title, sub, go (link text), href, act (text of a second, quiet button), key, main}:
    the second button raises x-act (key) on the panel."""

    def __init__(self, **properties):
        super().__init__(**properties)
        it = self.item
        self.dom_nodes["icon"].textContent = it.get("icon") or ""
        self.title_label.text = it["title"]
        self.sub_label.text = it.get("sub") or ""
        self.sub_label.visible = bool(it.get("sub"))
        link = self.dom_nodes["link"]
        if it.get("href"):
            link.setAttribute("href", it["href"])
            link.textContent = it.get("go") or "Open"
            link.setAttribute("aria-label", "%s: %s" % (it.get("go") or "Open", it["title"]))
            link.classList.toggle("primary", bool(it.get("main")))
        else:
            link.remove()
        self.act_button.visible = bool(it.get("act"))
        self.act_button.text = it.get("act") or ""
        state.set_control_attr(self.act_button, "aria-label", "%s: %s" % (it.get("act") or "", it["title"]))

    @handle("act_button", "click")
    def act_button_click(self, **event_args):
        self.parent.raise_event("x-act", key=self.item.get("key"))
