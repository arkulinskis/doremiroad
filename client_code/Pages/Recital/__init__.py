import anvil.server
from anvil import *
from anvil.js import window

from ._anvil_designer import RecitalTemplate
from ... import dr, homework, lifetime, state

BACK = "dr.recital"   # [{"t": take-back token, "title", "r": recital title}]


class Recital(RecitalTemplate):
    """#recital (the owner's recitals), #recital/listen/<key> (the audience) and #recital/play/<key> (the players).
    server_code/Recitals.py decides what each key may do. No list of recitals, no comments, no counts."""

    def __init__(self, args=(), **properties):
        super().__init__(**properties)
        args = list(args)
        self._what = args[0] if len(args) > 1 and args[0] in ("listen", "play") else ""
        self._key = args[1] if self._what else ""
        self._edit = None
        self._r: dict = {"recitals": []}
        self._title = ""
        for b in (self.own_box, self.prog_box, self.stage_box, self.closed_box, self.error_label, self.send_error, self.send_box):
            b.visible = False
        self.own_panel.add_event_handler("x-own", self._own)
        self.mine_panel.add_event_handler("x-act", self._take_back)
        self.rec.max_s = 90
        if self._what == "listen":
            self._listen()
        elif self._what == "play":
            self._stage()
        else:
            self._mine()

    def _closed(self, r):
        self.closed_box.visible = True
        self.closed_label.text = (r or {}).get("error") or "It couldn't be loaded. Check your connection and open the link again."

    # ---------------------------------------------------------------- the owner
    def _mine(self):
        self.own_box.visible = True
        me = state.me()
        self.dom_nodes["signin"].style.display = "none" if me else ""
        self.form_box.visible = self.new_button.visible = False
        if me:
            r = state.call("recitals_mine")
            if r:
                self._draw(r)

    def _draw(self, r):
        self._r = r
        rows = r["recitals"]
        self.own_panel.items = [{"r": x} for x in rows]
        self.new_button.visible = bool(rows)
        self._form(None if rows else {})

    def _form(self, x):
        """x = None: no form; {}: a new recital; a recital: change it."""
        self.form_box.visible = x is not None
        self.error_label.visible = False
        if x is None:
            return
        self._edit = x.get("id")
        today = dr.today()
        self.title_box.text, self.intro_box.text = x.get("title") or "", x.get("intro") or ""
        self.dom_nodes["date"].value = x.get("date") or homework.add_days(today, 14)
        self.dom_nodes["ends"].value = x.get("ends") or homework.add_days(today, 28)
        self.save_button.text = "Save" if self._edit else "Make the recital"
        self.cancel_button.visible = bool(self._r["recitals"])

    @handle("new_button", "click")
    def new_button_click(self, **event_args):
        self._form({})

    @handle("cancel_button", "click")
    def cancel_button_click(self, **event_args):
        self._form(None)

    @handle("save_button", "click")
    def save_button_click(self, **event_args):
        r = anvil.server.call("recital_save", self._edit, {"title": self.title_box.text or "", "intro": self.intro_box.text or "",
                                                           "date": str(self.dom_nodes["date"].value), "ends": str(self.dom_nodes["ends"].value)})
        if r["ok"]:
            self._draw(r)
            return
        self.error_label.text, self.error_label.visible = r["error"], True
        if r.get("full"):
            lifetime.offer("More recital pages")

    def _own(self, what, value, **event_args):
        if what == "edit":
            self._form(value)
            window.scrollTo(0, 0)
            return
        r = None
        if what == "delete":
            if confirm("Delete this recital and every recording in it?"):
                r = state.call("recital_delete", value)
        elif what == "links":
            if confirm("Make new links? The old ones stop working at once."):
                r = state.call("recital_new_links", value)
        else:
            r = state.call("recital_item", value, "delete" if what == "delete_item" else what)
        if r:
            self._draw(r)

    # ---------------------------------------------------------------- the audience
    def _listen(self):
        r = anvil.server.call("recital_open", self._key)
        if not r["ok"]:
            return self._closed(r)
        self.prog_box.visible = True
        state.heading(self.prog_title, 1)
        self.prog_date.text = homework.nice_date(r["date"])
        self.prog_title.text = r["title"]
        self.prog_intro.text = r["intro"]
        self.prog_intro.visible = bool(r["intro"])
        self.prog_panel.items = [{"i": i, "x": x, "key": self._key} for i, x in enumerate(r["items"])]
        self.prog_note.text = ("" if r["items"] else "The programme is still empty. Come back closer to the date. ") + \
            "This page is private to people with the link and closes after %s." % homework.nice_date(r["ends"])

    # ---------------------------------------------------------------- the players
    def _stage(self):
        r = anvil.server.call("recital_stage", self._key)
        if not r["ok"]:
            return self._closed(r)
        self.stage_box.visible = True
        state.heading(self.stage_title, 1)
        self.stage_title.text = "Play in %s" % r["title"]
        self.stage_lede.text = ("On %s. Record one piece, up to 90 seconds, as often as you like, and send the one you're happy with. Sound only: no camera. "
                                "Your teacher listens first and puts it on the programme." % homework.nice_date(r["date"]))
        if not r["left"]:
            self.stage_lede.text = "The programme is full. Tell whoever sent you this link."
            self.rec.visible = False
        self.piece_drop.items = [(p["title"], p["key"]) for p in r["pieces"]]
        self._title = r["title"]
        state.set_control_attr(self.nick_box, "maxlength", "24")
        state.set_control_attr(self.piece_drop, "aria-label", "Your piece")
        self._sent_list()

    def _sent_list(self):
        rows = dr.store_get(BACK, None) or []
        self.mine_box.visible = bool(rows)
        self.mine_panel.items = [{"icon": "🎵", "title": x["title"], "sub": x["r"], "act": "Take it back", "key": x["t"]} for x in rows]

    @handle("rec", "changed")
    def rec_changed(self, **event_args):
        self.send_box.visible = self.rec.has_take()

    @handle("send_button", "click")
    def send_button_click(self, **event_args):
        t = self.rec.take()
        self.send_error.visible = False
        if not t:
            return
        if not self.ok_box.checked:
            self.send_error.text, self.send_error.visible = "Tick the box first.", True
            return
        r = anvil.server.call("recital_send", self._key, self.nick_box.text or "", self.piece_drop.selected_value, t["kind"], t["ev"], t["media"])
        if not r["ok"]:
            self.send_error.text, self.send_error.visible = r["error"], True
            return
        dr.store_set(BACK, [{"t": r["token"], "title": r["title"], "r": self._title}] + (dr.store_get(BACK, None) or [])[:11])
        self.rec.clear()
        self.send_box.visible = False
        dr.sfx("win")
        state.toast("Sent. You can take it back on this page at any time.", "ok")
        self._sent_list()

    def _take_back(self, key, **event_args):
        if not confirm("Take this recording back? It is deleted from the recital."):
            return
        r = anvil.server.call("recital_take_back", key)
        rows = [x for x in dr.store_get(BACK, None) or [] if x["t"] != key]
        dr.store_set(BACK, rows)
        state.toast("Deleted from the recital." if r["ok"] else r["error"], "ok")
        self._sent_list()

    @handle("", "show")
    def form_show(self, **event_args):
        dr.ambient(False)

    def leave(self):
        self.rec.stop()
