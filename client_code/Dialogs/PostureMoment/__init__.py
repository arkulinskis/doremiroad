from anvil import *

from ._anvil_designer import PostureMomentTemplate
from ... import posture, state


class PostureMoment(PostureMomentTemplate):
    """One posture moment between two levels (posture.py): a drawing, what to do, why. One press and it is gone."""

    def __init__(self, moment=None, **properties):
        super().__init__(**properties)
        m = moment or posture.MOMENTS[0]
        self.art.content = m["art"]
        self.title_label.text = m["title"]
        state.heading(self.title_label, 2)
        self.do_label.text = m["do"]
        self.why_label.text = m["why"]

    @handle("", "show")
    def form_show(self, **event_args):
        state.focus(self.go_button)

    @handle("go_button", "click")
    def go_button_click(self, **event_args):
        self.raise_event("x-close-alert", value=None)

    @handle("off_button", "click")
    def off_button_click(self, **event_args):
        posture.set_wanted(False)
        self.raise_event("x-close-alert", value=None)
