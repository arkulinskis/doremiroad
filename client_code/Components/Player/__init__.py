from anvil import *
import anvil.js
import anvil.media
from anvil.js import window

from ._anvil_designer import PlayerTemplate
from ... import dr, state


class Player(PlayerTemplate):
    """One recording with a play button and a picture of it (DR.Player). Sound comes as a media object, notes as events."""

    def __init__(self, **properties):
        self._api = None
        self._url = None
        self._loader = None
        super().__init__(**properties)
        self.label("the recording")

    def label(self, what):
        self._what = what
        state.set_control_attr(self.play_button, "aria-label", "Play " + what)

    def later(self, loader):
        """loader() -> {"kind", "ev", "audio"} or None; called when somebody presses play (nothing is fetched before)."""
        self._loader = loader

    def show_notes(self, ev):
        self.stop()
        opts = dr.js({"ev": ev})
        opts.onEnd = anvil.js.report_exceptions(self._ended)
        self._api = window.DR.Player(self.dom_nodes["canvas"], opts)

    def show_audio(self, media):
        self.stop()
        self._url = anvil.media.TempUrl(media)
        opts = dr.js({})
        opts.url = self._url.url
        opts.onEnd = anvil.js.report_exceptions(self._ended)
        self._api = window.DR.Player(self.dom_nodes["canvas"], opts)

    def _ended(self, *args):
        self.play_button.text = "▶"

    @handle("play_button", "click")
    def play_button_click(self, **event_args):
        if self._api is None and self._loader is not None:
            r = self._loader()
            if not r:
                return
            if r.get("kind") == "notes":
                self.show_notes(r["ev"])
            else:
                self.show_audio(r["audio"])
        if self._api is not None:
            self.play_button.text = "■" if self._api.toggle() else "▶"

    def stop(self):
        if self._api is not None:
            try:
                self._api.destroy()
            except Exception:
                pass
            self._api = None
        if self._url is not None:
            self._url.revoke()
            self._url = None

    @handle("", "hide")
    def form_hide(self, **event_args):
        self.stop()
