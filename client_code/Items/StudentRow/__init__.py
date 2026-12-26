from anvil import *

from ._anvil_designer import StudentRowTemplate
from ... import homework, state


class StudentRow(StudentRowTemplate):
    """A student on one line, everything else behind "More". item = {"s": the row the server made (Studio.row_view), "view":
    "teacher" | "mine" | "example", "open": bool}. The student's own page shows the same row, without the buttons.
    Raises x-do (what, sid, value) on the panel: give, pick, clear, note, diary, remove."""

    def __init__(self, **properties):
        super().__init__(**properties)
        s, view = self.item["s"], self.item["view"]
        self._s, self._teacher = s, view == "teacher"
        self.nick_label.text = s["nick"]
        state.heading(self.nick_label, 3)
        self.seen_label.text = self._played()
        week = s["week"]
        top = max([20] + week)
        self.dom_nodes["bars"].innerHTML = "".join('<i style="height:%d%%"%s></i>' % (max(4, int(100 * m / top)), "" if m else ' class="zero"') for m in week)
        self.dom_nodes["bars"].setAttribute("aria-label", "Minutes in the last seven days: %s" % ", ".join(str(m) for m in week))
        self.min_label.text = "%d min" % s["minutes"]
        hard = s["hard"]
        if hard:
            h = hard[0]
            self.hard_label.text = "%s, %s" % (homework.place_label(h["w"]), homework.bar_label(h["b"]))
            self.hard_sub.text = "missed in %d of the last %d tries%s" % (h["miss"], h["of"], " · %d more" % (len(hard) - 1) if len(hard) > 1 else "")
        else:
            self.hard_label.text = "No hard bars"
            self.hard_label.role = ["drs-hardtxt", "drs-calm"]
            self.hard_sub.text = "none missed twice or more"
        ideas = s["next"]
        self._idea = ideas[0] if ideas else None
        if self._idea:
            title, sub = homework.task_label(self._idea["task"])
            self.next_label.text = "%s · %s" % (title, sub.split(" · ", 1)[-1])
            self.why_label.text = self._idea["why"]
        else:
            self.next_label.text = "Nothing to suggest"
            self.why_label.text = "The homework covers it"
        self.give_button.visible = self._teacher and bool(self._idea)
        state.set_control_attr(self.give_button, "aria-label", "Give %s: %s" % (s["nick"], self.next_label.text))
        self.more_box.visible = False
        self.own_box.visible = self._teacher
        self.note_box_wrap.visible = self._teacher
        if self.item.get("open"):
            self._open(True)

    def _played(self):
        s = self._s
        if not s["last"]:
            return "hasn't played yet"
        n = homework.days_between(s["last"], self.item["today"])
        return "played today" if n <= 0 else "played yesterday" if n == 1 else "last played %d days ago" % n

    def _open(self, on):
        self.more_box.visible = on
        self.more_button.text = "Less" if on else "More"
        state.set_control_attr(self.more_button, "aria-expanded", "true" if on else "false")
        if not on:
            return
        s = self._s
        hw = s["homework"]
        self.hw_label.text = "No homework at the moment." if not hw else homework.due_text(hw["d"], self.item["today"]).capitalize() + (" · “%s”" % hw["n"] if hw["n"] else "")
        lines: list = []
        for t, ok in zip((hw or {}).get("x") or [], (hw or {}).get("done") or []):
            title, sub = homework.task_label(t)
            lines.append({"icon": "✅" if ok else "▫️", "text": "%s · %s" % (title, sub.split(" · ", 1)[-1])})
        self.hw_panel.items = lines
        self.clear_button.visible = bool(hw)
        rest = []
        for x in s["next"][1:]:
            title, sub = homework.task_label(x["task"])
            rest.append({"icon": "💡", "title": "%s · %s" % (title, sub.split(" · ", 1)[-1]), "sub": x["why"], "act": "Give it" if self._teacher else "", "key": x["task"]})
        self.ideas_box.visible = bool(rest)
        self.ideas_panel.items = rest
        self.hard_panel.items = [{"icon": "🎯", "text": "%s, %s: missed in %d of %d tries" % (homework.place_label(h["w"]), homework.bar_label(h["b"]), h["miss"], h["of"])}
                                 for h in s["hard"]] or [{"icon": "✨", "text": "None at the moment."}]
        done = homework.cleared_lines(s["cleared"][:8])
        self.done_panel.items = done
        self.done_empty.visible = not done
        if self._teacher:
            self.note_box.text = s.get("note") or ""
            state.set_control_attr(self.note_box, "maxlength", "1000")
            n = s["diary"]
            self.diary_button.visible = bool(n)
            self.diary_button.text = "Listen to %d recording%s" % (n, "" if n == 1 else "s")
            self.diary_label.text = "" if n else "No recordings sent."
        self.ideas_panel.add_event_handler("x-act", self._idea_given)

    def _do(self, what, value=None):
        self.parent.raise_event("x-do", what=what, sid=self._s["id"], value=value, row=self)

    def _idea_given(self, key, **event_args):
        self._do("give", key)

    def show_diary(self, rows):
        self.diary_panel.items = [{"d": d, "delete": False} for d in rows]
        self.diary_button.visible = False

    @handle("more_button", "click")
    def more_button_click(self, **event_args):
        self._open(not self.more_box.visible)

    @handle("give_button", "click")
    def give_button_click(self, **event_args):
        if self._idea:
            self._do("give", self._idea["task"])

    @handle("pick_button", "click")
    def pick_button_click(self, **event_args):
        self._do("pick")

    @handle("clear_button", "click")
    def clear_button_click(self, **event_args):
        self._do("clear")

    @handle("note_button", "click")
    def note_button_click(self, **event_args):
        self._do("note", self.note_box.text or "")

    @handle("diary_button", "click")
    def diary_button_click(self, **event_args):
        self._do("diary")

    @handle("remove_button", "click")
    def remove_button_click(self, **event_args):
        self._do("remove")
