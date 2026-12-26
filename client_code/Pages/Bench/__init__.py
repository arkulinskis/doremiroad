from anvil import *

from ._anvil_designer import BenchTemplate
from ... import dr, game, router, state


class Bench(BenchTemplate):
    """#bench: pick a song for two players; #bench/<song> plays it (Pages/Play)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.heading(self.title_label, 1)
        if not game.ensure():
            self.lede_label.text = "The songs didn't load. Check your connection and open this page again."
            return
        songs = sorted(game.S["songs"]["songs"], key=lambda s: (s["level"], s["title"]))
        self.songs_panel.items = [{"icon": "👥", "title": s["title"], "sub": "%s · %d:%02d" % (["Easy", "Medium", "Harder"][s["level"] - 1], *divmod(int(s["seconds"] / 0.7), 60)),
                                   "go": "Play", "href": router.href("bench", s["key"])} for s in songs]

    @handle("", "show")
    def form_show(self, **event_args):
        dr.ambient(False)
