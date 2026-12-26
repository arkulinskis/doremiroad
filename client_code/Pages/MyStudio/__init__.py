from anvil import *

from ._anvil_designer import MyStudioTemplate
from ... import dr, game, homework, router, state, studio


class MyStudio(MyStudioTemplate):
    """#join/<code>: a student or parent sees whose studio it is and what will be visible, then joins with a nickname.
    #mystudio: the same row the teacher sees, homework, the teacher's pieces, and leaving (which deletes it)."""

    def __init__(self, args=(), page="join", **properties):
        super().__init__(**properties)
        state.heading(self.title_label, 1)
        self._code = args[0] if page == "join" and args else ""
        self.error_label.visible = False
        self.join_box.visible = self.mine_box.visible = False
        if not game.ensure():
            self.title_label.text = "The road didn't load"
            self.lede_label.text = "Check your connection and open this page again."
            return
        state.set_control_attr(self.nick_box, "maxlength", "24")
        state.set_control_attr(self.nick_box, "autocomplete", "nickname")
        state.set_control_attr(self.code_box, "maxlength", "12")
        if studio.joined():
            r = studio.sync(quiet=False)
            if r:
                self._mine(r)
                return
        self._join()

    # ---------------------------------------------------------------- joining
    def _join(self):
        self.join_box.visible, self.mine_box.visible = True, False
        self.code_field.visible = not self._code
        name = ""
        if self._code:
            p = state.call_quiet("join_peek", self._code)
            if p and p.get("ok"):
                name = p["name"]
            else:
                self.code_field.visible, self._code = True, ""
                self.error_label.text = (p or {}).get("error") or "The studio couldn't be looked up. Check your connection."
                self.error_label.visible = True
        self.title_label.text = "Join the studio of %s" % name if name else "Join a teacher's studio"
        self.lede_label.text = "Your teacher sees how your practice goes, and homework lands here by itself. No account needed."
        w = homework.week(dr.today())
        hard = game.hard_bars(2)
        S = game.S
        rows = [{"icon": "🏷️", "text": "The nickname you type here"},
                {"icon": "⏱️", "text": "Minutes per day for two weeks. Right now: %d minutes in the last 7 days" % w["minutes"]},
                {"icon": "✅", "text": "What you cleared. Right now: %s" % (", ".join(x["text"] for x in homework.cleared_lines(w["cleared"][:3])) or "nothing this week")},
                {"icon": "🎯", "text": "Bars that go wrong often. Right now: %s" % (", ".join("%s of %s" % (homework.bar_label(h["b"]), homework.place_label(h["w"])) for h in hard[:2]) or "none")},
                {"icon": "⭐", "text": "Stars, where you are on the road, and your streak. Right now: %d stars" % S["status"]["stars"]},
                {"icon": "🎙️", "text": "Recordings, only the ones you send"}]
        self.see_panel.items = rows

    @handle("join_button", "click")
    def join_button_click(self, **event_args):
        self.error_label.visible = False
        bad = ""
        if not self._code and not (self.code_box.text or "").strip():
            bad = "Type the code your teacher gave you."
        elif not (self.nick_box.text or "").strip():
            bad = "Type a first name or a nickname."
        elif not self.ok_box.checked:
            bad = "Tick the box when you have seen what your teacher will see."
        r = None
        if not bad:
            import anvil.server
            S = game.S
            r = anvil.server.call("join", self._code or self.code_box.text, self.nick_box.text, S["progress"] if S["guest"] else None, dr.today())
            if not r["ok"]:
                bad = r["error"]
        if bad or r is None:
            self.error_label.text = bad
            self.error_label.visible = True
            return
        studio.keep(r)
        dr.sfx("unlock")
        router.replace("mystudio")
        self._mine(r)
        router.refresh_shell()

    # ---------------------------------------------------------------- in a studio
    def _mine(self, r):
        self.join_box.visible, self.mine_box.visible = False, True
        self.title_label.text = "In the studio of %s" % r["studio"]
        self.lede_label.text = "You are %s here. This page updates after every run." % r["row"]["nick"]
        self.row_panel.items = [{"s": r["row"], "view": "mine", "today": dr.today(), "open": True}]
        hw = r.get("homework")
        self.hw_box.visible = bool(hw)
        if hw:
            self.hw_label.text = homework.due_text(hw["d"], dr.today()).capitalize()
        p = r.get("pieces") or []
        self.pieces_box.visible = bool(p)
        self.pieces_panel.items = [{"icon": "🎼", "title": x["title"], "sub": "two hands" if x["hands"] == 2 else "right hand", "go": "Open", "href": router.href("piece", x["key"])} for x in p]

    @handle("leave_button", "click")
    def leave_button_click(self, **event_args):
        if confirm("Leave this studio? Your row, homework and recordings there are deleted for good. Your road and stars stay yours."):
            if state.call("studio_leave", studio.token() or None):
                studio.forget()
                state.toast("You left. Everything the studio had about you is deleted.", "ok")
                router.go("map")

    @handle("", "show")
    def form_show(self, **event_args):
        dr.ambient(False)
