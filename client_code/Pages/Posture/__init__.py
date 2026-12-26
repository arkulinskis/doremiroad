from anvil import *

from ._anvil_designer import PostureTemplate
from ... import dr, game, posture


class Posture(PostureTemplate):
    """#posture: all six moments, their source, and the switch."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        game.ensure()
        self.on_box.checked = posture.wanted()
        self.dom_nodes["list"].innerHTML = "".join('<article><div class="drq-art">%s</div><div><h2>%s</h2><p>%s</p><p class="muted">%s</p></div></article>'
                                                   % (m["art"], m["title"], m["do"], m["why"]) for m in posture.MOMENTS)

    @handle("on_box", "change")
    def on_box_change(self, **event_args):
        posture.set_wanted(bool(self.on_box.checked))

    @handle("", "show")
    def form_show(self, **event_args):
        dr.ambient(False)
