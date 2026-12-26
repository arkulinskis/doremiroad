from anvil import *
import anvil.js
from anvil.js import window

from ._anvil_designer import PlayTemplate
from ... import dr, game, homework, posture, router, state, studio

SPEEDS = {"75": 0.75, "50": 0.5}
NEXT_MODE = {"learn": "practice", "practice": "perform", "right": "left", "left": "both"}
EASIER = {"perform": ("🎯 Practice it at 70% speed", "practice"), "practice": ("🐢 Learn it note by note", "learn"),
          "both": ("👉 Right hand alone", "right")}


def _loose(x) -> dict:
    """A level dict once loaded (the validator would type it None for good)."""
    return x


class Play(PlayTemplate):
    """#play/<level key>[/75|50], #play/daily and #play/song/<song>/<learn|practice|perform> (Operate, full screen): the
    level engine (Components/Stage) with the pause menu (Dialogs/Pause), the fail card (Dialogs/Fail) and the results
    (Dialogs/Results). Escape or leaving the tab pauses. The result goes to the server (game.act), which checks it and
    hands out the rewards. A road level can run slower (75% / 50%: one star at most, no leaderboard score); failed and
    quit runs still count their playing time in the practice log (game.log_practice).
    Also here: #play/piece/<key>/<mode> (a piece somebody brought), #loop/<where>/<bar> (one hard bar, slowly first) and
    #bench/<song or p.piece> (two players; nothing is scored on the server, only the minutes count)."""

    def __init__(self, args=(), page="play", **properties):
        super().__init__(**properties)
        a = list(args)
        self._arg = a[0] if a else ""
        self._kind = page if page in ("loop", "bench") else self._arg if self._arg in ("daily", "song", "piece") else "level"
        self._song = a[1] if self._kind in ("song", "piece") and len(a) > 1 else ""
        self._mode = a[2] if self._kind in ("song", "piece") and len(a) > 2 and a[2] in game.SONG_MODES else "learn"
        self._bar = a[1] if self._kind == "loop" and len(a) > 1 else ""
        self._src: dict = {}
        self._speed = SPEEDS.get(a[1], 1.0) if self._kind == "level" and len(a) > 1 else 1.0
        self._x = _loose(None)
        self._level = _loose(None)
        self._pause_open = False
        self._t0 = 0.0
        self._logged = True
        self._keys = anvil.js.report_exceptions(self._on_key)
        self._vis = anvil.js.report_exceptions(self._on_visibility)
        ok = game.ensure()
        if ok and self._kind == "daily":
            self._level = _loose(game.S["daily"]["level"])
        elif ok and self._kind == "song":
            self._level = _loose(game.song_level(self._song, self._mode))
        elif ok and self._kind == "piece":
            p = game.piece(self._song)
            self._level = _loose(p["modes"].get(self._mode) if p else None)
        elif ok and self._kind == "loop":
            self._src = game.loop_source(self._arg, self._bar) or {}
            if self._src:
                step = {"t": "rush", "title": homework.bar_label(self._bar), "seq": self._src["cut"], "bpm": self._src["bpm"], "hint": True}
                self._level = _loose({"key": "loop", "name": self._src["title"], "data": {"steps": [step], "pass": 0}})
        elif ok and self._kind == "bench":
            if self._arg.startswith("p."):
                p = game.piece(self._arg[2:])
                self._level = _loose(p["modes"].get("both") if p else None)
            else:
                self._level = _loose(game.song_level(self._arg, "both"))
        elif ok:
            self._x = game.find_level(self._arg)
            if self._x and (game.unlocked(self._arg) or game.rec(self._arg)["stars"]):
                self._level = _loose(self._x["l"])
        if self._level is not None and not self._has_rush():
            self._speed = 1.0
        self.missing_box.visible = self._level is None
        self.stage.visible = self._level is not None
        if self._kind in ("piece", "loop", "bench"):
            self.missing_title.text = {"piece": "This piece can't be opened here", "loop": "That bar can't be found any more",
                                       "bench": "This one can't be split for two players"}[self._kind]
            self.missing_text.text = "It may have been changed or removed. Pick another one from the Song Shelf."
        if self._kind != "level" and self._kind != "daily":
            self.dom_nodes["missing_link"].setAttribute("href", "#songs")
            self.dom_nodes["missing_link"].textContent = "Open the Song Shelf"
        if self._kind == "song":
            self.missing_title.text = "This song isn't on the shelf"
            self.missing_text.text = "It may have been renamed. Pick another one from the Song Shelf."

    # ---------------------------------------------------------------- helpers
    def _has_rush(self):
        return any(s.get("t") == "rush" for s in (self._level or {}).get("data", {}).get("steps") or [])

    def _mode_line(self, mode):
        return "%s %s (%s)" % (game.SONG_MODE_ICONS[mode], game.SONG_MODE_NAMES[mode], game.SONG_MODE_SUBS[mode])

    def _subtitle(self):
        if self._kind == "daily":
            return "Daily Practice · " + game.S["today"]
        if self._kind == "song":
            return "Song Shelf · " + self._mode_line(self._mode)
        if self._kind == "piece":
            return self._mode_line(self._mode)
        if self._kind == "loop":
            return "Loop · " + homework.bar_label(self._bar)
        if self._kind == "bench":
            return "Two players · the blue notes are for the left side"
        x = self._x
        line = x["t"]["name"] + (" · Trial" if x["l"]["data"].get("trial") else " · Level %d" % (x["i"] + 1))
        return line + (" · %d%% speed" % round(self._speed * 100) if self._speed < 1 else "")

    def _back(self):
        self.stage.destroy()
        if self._kind == "piece":
            router.go("piece", self._song)
        elif self._kind == "bench":
            router.go("bench")
        else:
            router.go("songs" if self._kind == "song" or (self._kind == "loop" and not self._arg.startswith("l.")) else "map")

    def _back_text(self):
        return {"song": "Back to the Song Shelf", "piece": "Back to the piece", "bench": "Pick another song"}.get(self._kind, "Back to the map")

    def _where(self):
        """The key the server keeps this run's hard bars under."""
        return self._song if self._kind == "song" else "p." + self._song if self._kind == "piece" else "l." + self._arg if self._kind == "level" else None

    def _hard(self):
        """The hardest bar of what was just played, or None (at least two misses in the last five tries)."""
        w = self._where()
        if not w:
            return None
        for h in game.hard_bars(2):
            if h["w"] == w or (self._kind == "level" and h["w"].rpartition(".")[0] == w):
                return h
        return None

    def _loop_text(self):
        h = self._hard()
        return "🔁 Loop %s (missed in %d of %d tries)" % (homework.bar_label(h["b"]), h["miss"], h["of"]) if h else ""

    def _go_loop(self):
        h = self._hard()
        if h:
            router.go("loop", h["w"], h["b"])

    def _start(self):
        if dr.ear_on() and (self._kind == "bench" or not dr.ear_can(self._level.get("data"))):
            dr.ear_stop()
            state.toast("This one has two hands or chords, and the microphone hears one note at a time. Play it on the screen or with a MIDI cable.")
        eq = game.S["progress"]["equip"]
        self.stage.start(self._level, self._subtitle(), eq.get("skins") or "classic", eq.get("trails") or "lantern",
                         self._speed, loop_bpm=self._src.get("bpm") or 0, duo=self._kind == "bench")
        self._t0 = dr.now_ms()
        self._logged = False

    def _log_unfinished(self, bars=None):
        """A run that ended without a saved result (failed, quit, restarted, left): its time goes in the practice log."""
        if self._logged or not self._t0:
            return
        self._logged = True
        game.log_practice((dr.now_ms() - self._t0) / 1000.0, "run", self._where(), bars or self.stage.bars() or None)

    def _homework_ticks(self):
        s = homework.stored()
        return (s["hw"], homework.ticks(s["hw"])) if s else (None, [])

    # ---------------------------------------------------------------- page events
    @handle("", "show")
    def form_show(self, **event_args):
        dr.ambient(False)
        window.document.addEventListener("keydown", self._keys)
        window.document.addEventListener("visibilitychange", self._vis)
        if self._level is not None:
            self._start()

    def leave(self):
        window.document.removeEventListener("keydown", self._keys)
        window.document.removeEventListener("visibilitychange", self._vis)
        if self.stage.running() and not self.stage.is_over():
            self._log_unfinished()
        self.stage.destroy()

    def _on_key(self, event):
        if getattr(event, "key", None) == "Escape" and not self._pause_open and self.stage.running() and not self.stage.is_over():
            self.stage_paused()

    def _on_visibility(self, event):
        if window.document.hidden and self.stage.running() and not self.stage.is_paused() and not self.stage.is_over():
            self.stage_paused()

    @handle("stage", "paused")
    def stage_paused(self, **event_args):
        if self._pause_open or not self.stage.running():
            return
        from ...Dialogs.Pause import Pause
        from ...Dialogs.Settings import Settings
        self._pause_open = True
        self.stage.pause()
        try:
            choice = alert(Pause(), buttons=[], role="app-dialog", dismissible=True)
            while choice == "settings":
                alert(Settings(), buttons=[], large=True, role="app-dialog", dismissible=True)
                self.stage.relabel()
                choice = alert(Pause(), buttons=[], role="app-dialog", dismissible=True)
        finally:
            self._pause_open = False
        dr.sfx("click")
        if choice == "restart":
            self._log_unfinished()
            self._start()
        elif choice == "quit":
            self._log_unfinished()
            self._back()
        else:
            self.stage.resume()

    def _slower(self):
        """What the fail card offers instead of the same pace again: (button text, what it opens) or None."""
        if self._kind in ("song", "piece"):
            return EASIER.get(self._mode)
        if self._kind == "level" and self._has_rush() and self._speed > 0.5:
            nxt = 0.75 if self._speed >= 1 else 0.5
            return "🐢 Try at %d%% speed" % round(nxt * 100), nxt
        return None

    @handle("stage", "failed")
    def stage_failed(self, info, **event_args):
        from ...Dialogs.Fail import Fail
        self._log_unfinished((info.get("result") or {}).get("bars"))
        self.stage.keep_take(self._level["name"])
        posture.count_run()
        dr.sfx("fail")
        slower = self._slower()
        meter = info.get("reason") == "meter"
        if meter:
            text = "Too many misses in a row emptied the harmony meter. Watch the falling notes and land them on the line."
            if slower and self._kind == "level":
                text += " A slower run still clears the level."
        else:
            text = ("You reached %d%% accuracy; this one needs %d%%. Every attempt makes the road shorter."
                    % (round(info.get("accuracy") or 0), round(info.get("pass") or 0)))
        choice = alert(Fail(kicker=self._level["name"], title="The harmony broke" if meter else "Not quite there", text=text,
                            slower_text=slower[0] if slower else "",
                            back_text=self._back_text(), loop_text=self._loop_text()),
                       buttons=[], role="app-dialog", dismissible=False)
        if choice == "slower" and slower:
            if self._kind in ("song", "piece"):
                router.go("play", self._kind, self._song, slower[1])
                return
            self._speed = float(slower[1])
            router.replace("play", self._arg, str(int(round(self._speed * 100))))
            self._start()
            return
        self._after(choice)

    @handle("stage", "finished")
    def stage_finished(self, result, accuracy, **event_args):
        from ...Dialogs.Fail import Fail
        from ...Dialogs.Results import Results
        self.stage.keep_take(self._level["name"])
        posture.count_run()
        if self._kind == "bench":
            self._bench_done(result)
            return
        self._logged = True  # the server logs a finished run's time itself
        if self._kind == "loop":
            self._loop_done(result)
            return
        hw, before = self._homework_ticks()
        if self._kind == "daily":
            r = game.act("finish_daily", result)
        elif self._kind == "song":
            r = game.act("finish_song", self._song, self._mode, result)
        elif self._kind == "piece":
            r = game.act("finish_piece", self._song, self._mode, studio.token(), result)
        else:
            if self._speed < 1:
                result["speed"] = self._speed
            r = game.act("finish_level", self._arg, result)
        router.refresh_shell()
        if not r:
            choice = alert(Fail(kicker=self._level["name"], title="That didn't save",
                                text="Your run couldn't be recorded. Check your connection and try again.",
                                back_text=self._back_text()),
                           buttons=[], role="app-dialog", dismissible=False)
            self._after(choice)
            return
        report = dict(r["report"])
        if hw is not None:  # homework items this run ticked off
            after = homework.ticks(hw)
            ticked = []
            for i, t in enumerate(hw["x"]):
                if after[i] and not before[i]:
                    ticked.append(homework.task_label(t)[0])
            report["hw_ticked"] = ticked
            sm = homework.summary(hw)
            report["hw_count"] = "%d of %d done" % (sm["done"], sm["total"])
        if self._kind in ("song", "piece"):
            nxt = NEXT_MODE.get(self._mode)
            if nxt and self._kind == "piece" and not (game.piece(self._song) or {"modes": {}})["modes"].get(nxt):
                nxt = None
            res = Results(report=report, key=None, name=self._level["name"],
                          where=("Song Shelf · " if self._kind == "song" else "") + self._mode_line(self._mode), loop_text=self._loop_text(),
                          next_text=("Next: %s %s ▸" % (game.SONG_MODE_ICONS[nxt], game.SONG_MODE_NAMES[nxt])) if nxt else "",
                          back_text=self._back_text())
        else:
            res = Results(report=report, key=None if self._kind == "daily" else self._arg, name=self._level["name"], loop_text=self._loop_text())
        choice = alert(res, buttons=[], large=True, role="app-dialog", dismissible=False)
        self._posture()
        if choice == "loop":
            self._go_loop()
        elif choice == "next" and self._kind in ("song", "piece") and NEXT_MODE.get(self._mode):
            router.go("play", self._kind, self._song, NEXT_MODE[self._mode])
        elif choice == "next" and res.next_key:
            game.S["sel"] = res.next_terr
            router.go("play", res.next_key)
        elif choice == "again":
            self._start()
        else:
            if res.map_terr and self._kind == "level":
                game.S["sel"] = res.map_terr
            self._back()

    def _posture(self):
        """Between two runs, now and then: one look at how you sit (Dialogs/PostureMoment)."""
        m = posture.due()
        if m:
            from ...Dialogs.PostureMoment import PostureMoment
            posture.seen()
            alert(PostureMoment(moment=m), buttons=[], role="app-dialog", dismissible=True)

    def _loop_done(self, result):
        """The loop ended by itself: the bar holds at full speed, or a rest does more now than the next try."""
        from ...Dialogs.Fail import Fail
        lp = result.get("loop") or {}
        held = bool(lp.get("held"))
        game.act("finish_loop", self._arg, self._bar, held, result.get("time") or 0)
        router.refresh_shell()
        bar = homework.bar_label(self._bar)
        dr.sfx("win" if held else "step")
        if held:
            title, text = bar[:1].upper() + bar[1:] + " holds", "Twice clean at full speed, after %d tries. Now play it inside the whole piece." % int(lp.get("reps") or 0)
        else:
            title = "Enough for now"
            text = "%d tries, up to %d%% speed. Take a break: the bar stays on your list, and tomorrow it's often easier." % (int(lp.get("reps") or 0), round(100 * float(lp.get("speed") or 0.5)))
        whole = self._whole()
        choice = alert(Fail(kicker=self._level["name"], title=title, text=text, retry_text="▶ Play it in the piece" if whole else "Loop it again",
                            slower_text="Loop it again" if whole else "", back_text=self._back_text() if self._arg.startswith("l.") else "Back to the Song Shelf"),
                       buttons=[], role="app-dialog", dismissible=False)
        self._posture()
        if choice == "retry" and whole:
            router.go("play", *whole)
        elif choice in ("retry", "slower"):
            self._start()
        else:
            self._back()

    def _whole(self):
        """Where the looped bar comes from: the address to play the whole thing."""
        w = self._arg
        if w.startswith("l."):
            key = w[2:].rpartition(".")[0]
            return (key,) if game.find_level(key) else None
        mode = "left" if self._bar.startswith("l") else "practice"
        return ("piece", w[2:], mode) if w.startswith("p.") else ("song", w, mode)

    def _bench_done(self, result):
        from ...Dialogs.Fail import Fail
        self._logged = True
        game.log_practice((dr.now_ms() - self._t0) / 1000.0, "run")
        s = result.get("sides") or {}
        pct = [int(round(100.0 * float(v[0]) / v[1])) if v[1] else 0 for v in (s.get("l") or [0, 0], s.get("r") or [0, 0])]
        dr.sfx("win")
        both = min(pct)
        text = "Left side %d%%, right side %d%%. %s" % (pct[0], pct[1], "You were together nearly all the way." if both >= 80 else "Count one bar out loud before you start, then try again.")
        choice = alert(Fail(kicker=self._level["name"], title="Played together" if both >= 60 else "Nearly together", text=text, retry_text="Play again",
                            slower_text="Swap sides", back_text=self._back_text()), buttons=[], role="app-dialog", dismissible=False)
        if choice == "slower":
            state.toast("Change seats, then press play.")
        self._after("retry" if choice == "slower" else choice)

    def _after(self, choice):
        self._posture()
        if choice == "retry":
            self._start()
        elif choice == "loop":
            self._go_loop()
        else:
            self._back()
