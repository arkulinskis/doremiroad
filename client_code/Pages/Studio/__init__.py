from anvil import *
from anvil.js import window

from ._anvil_designer import StudioTemplate
from ... import dr, game, homework, lifetime, router, state, studio


def _example():
    """Three invented students for people who don't have a studio yet (labelled as an example on the page)."""
    today = dr.today()

    def s(nick, week, hard, nxt, last=0, at=""):
        return {"id": "", "nick": nick, "week": week, "minutes": sum(week), "hard": hard, "next": nxt, "last": homework.add_days(today, -last), "cleared": [],
                "homework": None, "diary": 0, "streak": 0, "stars": 0, "at": at, "note": ""}
    return [s("Mia", [12, 0, 15, 20, 0, 18, 11], [{"w": "ode-to-joy", "b": "r12", "miss": 4, "of": 5}],
              [{"task": "b:ode-to-joy:r12", "why": "Bar 12, right hand, missed in 4 of the last 5 tries"}]),
            s("Ben", [0] * 7, [], [{"task": "d", "why": "No playing in the last 7 days. The Daily Practice is a short way back in"}], 9),
            s("Cleo", [25, 22, 0, 30, 18, 0, 26], [{"w": "minuet-in-g", "b": "l3", "miss": 3, "of": 5}],
              [{"task": "s:minuet-in-g:both", "why": "Each hand is cleared alone, both together aren't"}], 1)]


class Studio(StudioTemplate):
    """#studio (Operate): the teacher's students on one screen, homework with reasons, own pieces, recitals. Guests and teachers
    without a studio see an example. Every number comes from server_code/Studio.py, which checks whose student it is."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        state.heading(self.title_label, 1)
        state.set_control_attr(self.name_box, "maxlength", "40")
        self.rows_panel.add_event_handler("x-do", self._do)
        self.pieces_panel.add_event_handler("x-act", self._piece_away)
        self.error_label.visible = False
        self._h: dict = {}
        self._settings = False
        game.ensure()
        self._load()

    def _load(self):
        me = state.me()
        r = state.call("studio_home", dr.today()) if me else None
        self._show(r or {"studio": None, "students": [], "limits": {}, "pieces": []})

    def _show(self, h):
        self._h = h
        me, st = state.me(), h["studio"]
        studio.set_teacher(bool(st))
        for p in h["pieces"]:
            game.PIECES.pop(p["key"], None)
        self.title_label.text = st["name"] if st else "Every student on one screen"
        self.code_box.visible = bool(st)
        self.set_box.visible = bool(me) and (not st or self._settings)
        self.open_button.text = "Save" if st else "Open my studio"
        self.newcode_button.visible = self.close_button.visible = bool(st)
        self.below_box.visible = bool(st)
        self.why_box.visible = not st
        self.dom_nodes["signin"].style.display = "none" if me else ""
        rows = h["students"]
        self.table_box.visible = bool(rows) or not st
        self.empty_box.visible = bool(st) and not rows
        self.example_label.visible = not st
        view = "teacher" if st else "example"
        self.rows_panel.items = [{"s": s, "view": view, "today": dr.today()} for s in (rows if st else _example())]
        if st:
            self.name_box.text = st["name"]
            self.code_label.text = st["code"][:4] + " " + st["code"][4:]
            n, top = len(rows), h["limits"]["students"]
            total = sum(s["minutes"] for s in rows)
            need = len([s for s in rows if not s["minutes"]])
            self.lede_label.text = ("%d student%s, %s minutes in the last seven days%s." % (n, "" if n == 1 else "s", dr.fmt(total),
                                    "" if not need else ". %d didn't play" % need)) if rows else "Your students join with the code on this page."
            self.room_label.text = "%d of %d places used" % (n, top)
            self.more_button.visible = lifetime.gate_on() and not lifetime.unlocked()
            self.more_button.text = "Room for 40 students: %s once" % ("$%d" % int(lifetime.status().get("price") or 49))
            self.pieces_panel.items = [{"icon": "🎼", "title": p["title"], "sub": "%s · %s" % ("two hands" if p["hands"] == 2 else "right hand", "students can play it" if p["shared"] else "only you"),
                                        "go": "Open", "href": router.href("piece", p["key"]), "act": "Delete", "key": p["key"]} for p in h["pieces"]]
        else:
            self.lede_label.text = "How long they played, which bars go wrong, and what to give next, with the reason for it."
            self.room_label.text = ""

    @handle("more_button", "click")
    def more_button_click(self, **event_args):
        lifetime.offer("A bigger studio")

    # ---------------------------------------------------------------- studio settings
    @handle("open_button", "click")
    def open_button_click(self, **event_args):
        r = state.call("studio_save", self.name_box.text or "", dr.today())
        if r:
            self._settings = False
            self._show(r)
            router.refresh_shell()

    @handle("name_box", "pressed_enter")
    def name_box_pressed_enter(self, **event_args):
        self.open_button_click()

    @handle("set_button", "click")
    def set_button_click(self, **event_args):
        self._settings = not self._settings
        self.set_box.visible = self._settings

    @handle("newcode_button", "click")
    def newcode_button_click(self, **event_args):
        if confirm("Make a new code? The old one stops working. Students who already joined stay."):
            r = state.call("studio_new_code", dr.today())
            if r:
                self._show(r)

    @handle("close_button", "click")
    def close_button_click(self, **event_args):
        if confirm("Close the studio? Every student's row, homework and recording here is deleted for good. Your students keep their own progress."):
            if state.call("studio_close"):
                studio.set_teacher(False)
                self._settings = False
                self._load()
                router.refresh_shell()

    @handle("copy_button", "click")
    def copy_button_click(self, **event_args):
        st = self._h["studio"]
        url = str(window.location.href).split("#")[0] + "#join/" + st["code"]
        try:
            window.navigator.clipboard.writeText(url)
            state.toast("Link copied. Send it to your students or their parents.", "ok")
        except Exception:
            alert(url, title="The link for your students")

    # ---------------------------------------------------------------- a student's row
    def _student(self, sid):
        return next(s for s in self._h["students"] if s["id"] == sid)

    def _do(self, what, sid, value, row, **event_args):
        s = self._student(sid)
        r = None
        if what == "give":
            r = state.call("studio_assign", sid, [value], 0, 0, 7, "", dr.today())
            if r:
                state.toast("%s gets it the next time Doremi Road is open." % s["nick"], "ok")
        elif what == "pick":
            from ...Dialogs.GiveTask import GiveTask
            c = alert(GiveTask(nick=s["nick"], pieces=[p for p in self._h["pieces"] if p["shared"]]), buttons=[], role="app-dialog", dismissible=True)
            if isinstance(c, dict):
                r = state.call("studio_assign", sid, [c["task"]], 0, 0, c["due"], c["note"], dr.today())
        elif what == "clear":
            if confirm("Take the homework of %s back?" % s["nick"]):
                r = state.call("studio_clear_homework", sid, dr.today())
        elif what == "note":
            if state.call("studio_note", sid, value):
                s["note"] = value
                state.toast("Note saved. Only you see it.", "ok")
        elif what == "diary":
            d = state.call("studio_diary", sid)
            if d:
                row.show_diary(d["diary"])
        elif what == "remove":
            if confirm("Remove %s? The row, the homework and the recordings here are deleted. Their own progress stays with them." % s["nick"]):
                r = state.call("studio_remove", sid, dr.today())
        if r:
            self._show(r)

    def _piece_away(self, key, **event_args):
        if confirm("Delete this piece? Your students can't open it any more."):
            if state.call("piece_delete", key):
                self._load()

    @handle("", "show")
    def form_show(self, **event_args):
        dr.ambient(False)
