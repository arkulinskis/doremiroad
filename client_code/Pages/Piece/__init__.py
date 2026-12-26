import json

import anvil.server
from anvil import *
import anvil.js
from anvil.js import window

from ._anvil_designer import PieceTemplate
from ... import dr, game, lifetime, router, state, studio

SAID_ICON = "ℹ️"


class Piece(PieceTemplate):
    """#piece/new: bring a piece from a MIDI or MusicXML file, or write it note by note (dr-piece.js; the file never leaves the
    browser). #piece/<key>: the ways to play it, and changing it for its owner. The server checks the notes again and
    decides who may open it (server_code/Studio.py)."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.heading(self.title_label, 1)
        self._key = args[0] if args and args[0] != "new" else ""
        self._ed = None
        self._p = None
        self._info: dict = {}
        self._start = None
        for x in (self.parts_box, self.file_error, self.error_label, self.play_box, self.make_box, self.list_box):
            x.visible = False
        state.set_control_attr(self.name_box, "maxlength", "60")
        state.set_control_attr(self.right_drop, "aria-label", "Part for the right hand")
        state.set_control_attr(self.left_drop, "aria-label", "Part for the left hand")
        state.set_control_attr(self.bar_drop, "aria-label", "Beats in a bar")
        self.bar_drop.items = [(str(n), n) for n in (2, 3, 4, 6)]
        self.bar_drop.selected_value = 4
        self.dom_nodes["file"].addEventListener("change", anvil.js.report_exceptions(self._file))
        if not game.ensure():
            self.lede_label.text = "The road didn't load. Check your connection and open this page again."
            return
        if self._key:
            game.PIECES.pop(self._key, None)
            self._p = game.piece(self._key)
            if self._p is None:
                self.title_label.text = "This piece can't be opened here"
                self.lede_label.text = "Its owner may have removed it, or it is private. Ask your teacher."
                return
            self._show_piece()
        else:
            self._make()

    # ---------------------------------------------------------------- playing it
    def _show_piece(self):
        p = self._p
        if p is None:
            return
        self.play_box.visible, self.make_box.visible = True, False
        self.title_label.text = p["title"]
        self.lede_label.text = ("Only you%s can open this piece." % (" and your students" if p["shared"] else "")) if p["mine"] else "From your teacher."
        stars = game.piece_stars(self._key)
        self.modes_panel.items = [{"icon": game.SONG_MODE_ICONS[m], "title": game.SONG_MODE_NAMES[m], "sub": "%s · %s" % (game.SONG_MODE_SUBS[m], game.stars_text(stars[m])),
                                   "go": "Play ▸", "href": router.href("play", "piece", self._key, m), "main": m == "learn"} for m in game.SONG_MODES if p["modes"].get(m)]
        self.edit_button.visible = p["mine"]
        two = bool(p["left"])
        self.dom_nodes["bench_link"].style.display = "" if two else "none"
        self.dom_nodes["bench_link"].setAttribute("href", router.href("bench", "p." + self._key))

    @handle("hear_button", "click")
    def hear_button_click(self, **event_args):
        p = self._p
        if p is not None:
            dr.preview(p["seq"], p["bpm"], 0, p["left"])

    @handle("edit_button", "click")
    def edit_button_click(self, **event_args):
        self._make()

    # ---------------------------------------------------------------- bringing or changing it
    def _make(self):
        dr.stop_preview()
        self.play_box.visible, self.make_box.visible = False, True
        me, p = state.me(), self._p
        self.title_label.text = "Change %s" % p["title"] if p else "Bring your piece"
        self.lede_label.text = "Two hands, chords and all. The game then teaches it like any song on the shelf: note by note, one hand, both hands, and the hard bars in a loop."
        self.dom_nodes["signup"].style.display = "none" if me else ""
        self.save_button.visible = bool(me)
        self.share_box.visible = bool(me) and (studio.is_teacher() or bool(p and p["shared"]))
        self.share_box.checked = bool(p["shared"]) if p else studio.is_teacher()
        if p:
            self.name_box.text, self.bpm_box.text = p["title"], str(p["bpm"])
            bars = [b for b in p["seq"].split("|") if b.strip()]
            whole = bars[1] if len(bars) > 1 else bars[0]
            n = sum(float(t.partition(":")[2] or 1) for t in whole.split())
            first = sum(float(t.partition(":")[2] or 1) for t in bars[0].split())
            self._start = {"r": p["seq"], "l": p["left"], "bpm": p["bpm"], "bar": n, "pickup": first if first < n - 0.01 else 0}
            self.bar_field.visible = False
        elif me:
            r = state.call_quiet("my_pieces")
            if r and r.get("ok"):
                self._room(r)
        window.setTimeout(dr.report(self._editor), 30)

    def _room(self, r):
        lim = r["limits"]
        n = len(r["pieces"])
        self.room_label.text = "%d of %d piece%s used" % (n, lim["pieces"], "" if lim["pieces"] == 1 else "s")
        self.list_box.visible = bool(r["pieces"])
        self.list_panel.items = [{"icon": "🎼", "title": x["title"], "sub": "two hands" if x["hands"] == 2 else "right hand", "go": "Open", "href": router.href("piece", x["key"])} for x in r["pieces"]]

    def _editor(self, *args):
        if self._ed is not None or not self.make_box.visible or router.current() is not self:
            return
        s = self._start or {}
        P = window.DR.Piece
        opts = dr.js({"bpm": s.get("bpm") or 90, "bar": s.get("bar") or 4, "pickup": s.get("pickup") or 0,
                      "r": dr.py(P.fromText(s["r"])) if s.get("r") else [], "l": dr.py(P.fromText(s["l"])) if s.get("l") else []})
        self._ed = window.DR.PieceEditor(self.dom_nodes["editor"], opts)

    def _file(self, event):
        def opened(text, *a):
            self.dom_nodes["file"].value = ""
            if not text:
                return
            r = json.loads(str(text))
            self.file_error.visible = bool(r.get("error"))
            self.file_error.text = r.get("error") or ""
            if r.get("error"):
                self.parts_box.visible = False
                self.said_panel.items = []
                return
            names = [("%s (%d notes, %s to %s)" % (p["name"], p["count"], p["lo"], p["hi"]), i) for i, p in enumerate(r["parts"])]
            self.right_drop.items = names
            self.left_drop.items = [("No left hand", -1), ("Cut the right-hand part at middle C", "split")] + names
            self.right_drop.selected_value, self.left_drop.selected_value = r["right"], r["left"]
            self.parts_box.visible = True
            if not (self.name_box.text or "").strip():
                self.name_box.text = r["title"]
            self._hands()
        window.DR.Piece.openInput(self.dom_nodes["file"]).then(dr.report(opened))

    def _hands(self):
        text = str(window.DR.Piece.hands(self.right_drop.selected_value, self.left_drop.selected_value))
        h = json.loads(text)
        if h.get("error"):
            self.file_error.text, self.file_error.visible = h["error"], True
            return
        self.file_error.visible = False
        self.bpm_box.text = str(h["bpm"])
        self.bar_field.visible = False
        self.said_panel.items = [{"icon": SAID_ICON, "text": x} for x in h["notes"]]
        if self._ed is not None:
            self._ed.load(text)

    @handle("right_drop", "change")
    def right_drop_change(self, **event_args):
        self._hands()

    @handle("left_drop", "change")
    def left_drop_change(self, **event_args):
        self._hands()

    @handle("bar_drop", "change")
    def bar_drop_change(self, **event_args):
        if self._ed is not None:
            self._ed.setBar(self.bar_drop.selected_value)

    @handle("bpm_box", "change")
    def bpm_box_change(self, **event_args):
        if self._ed is not None:
            self._ed.bpm(self.bpm_box.text or 90)

    def _bad(self, text):
        self.error_label.text = text
        self.error_label.visible = bool(text)

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        if self._ed is None:
            return
        d = json.loads(str(self._ed.data()))
        if d["problems"]:
            return self._bad("One hand can't play this yet. " + d["problems"][0] + " Pick that note above and change it.")
        if d["count"] < 4:
            return self._bad("The right hand needs at least four notes.")
        if not self.rights_box.checked:
            return self._bad("Tick the box that says you may use this piece.")
        r = anvil.server.call("piece_save", self._key or None, {"title": self.name_box.text or "", "r": d["r"], "l": d["l"], "bpm": self.bpm_box.text or 90},
                              True, bool(self.share_box.checked and self.share_box.visible))
        if not r["ok"]:
            self._bad(r["error"])
            if r.get("full"):
                lifetime.offer("More pieces of your own")
            return
        game.PIECES.pop(r["key"], None)
        dr.sfx("unlock")
        state.toast("Saved. Play it!", "ok")
        router.go("piece", r["key"])

    @handle("", "show")
    def form_show(self, **event_args):
        dr.ambient(False)

    def leave(self):
        dr.stop_preview()
        if self._ed is not None:
            self._ed.destroy()
            self._ed = None
