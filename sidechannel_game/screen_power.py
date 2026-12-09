"""
screen_power.py -- Levels 2 and 3: power-trace attacks, in the
retro style. Playable for demonstrations; still under development.

    Level 2  Simple power analysis: read all 16 key bits from ONE clean trace.
    Level 3  Signal-to-noise ratio: average many noisy traces until the key
             can be read.

Each lab has a HOW TO PLAY tour (tour.py) that starts by itself the first time.

The traces come from sim.py (numbers in config.py). The text and hints are in
power_rules.py, the short-answer questions in question_pools.py. Like Level 1,
each level has two parts that are played and scored separately:

    part A  trace challenge: inspect / acquire, submit the key   3 points
    part B  short response:  explain it in writing               7 points

  * key: 3 attempts worth 3 / 2 / 1 points; the same wrong key can't be
    submitted twice; feedback is only correct / incorrect. Solving it on any
    attempt passes A and moves on to B; 3 wrong attempts fail A and give the
    player a new seed. RESTART after an attempt also gives a new seed.
  * hint 1 is open from the start, hint 2 after 1 wrong attempt, hint 3 after 2
  * B: 70% (progress.PASS_FRACTION) passes; the full explanation only unlocks
    after it is submitted, so it can't be copied into the answer.
  * a part that wasn't perfect can be retried from the main menu's pop-up
  * a passed part can be replayed as PRACTICE (nothing is recorded)
"""

import tkinter as tk

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import audio
import config as cfg
import game_with_hints as g
import power_rules
import question_pools
import progress
import retro
import sim
from retro import C, Pips, RetroButton, font, panel, px, style_axes, topbar
from tour import TourMixin

BIT_MAX = g.points_for_attempt(1)        # 3 points for the key
COL_W_BASE = 290                         # left / right column width (96-DPI pixels)
SAMPLE_US = cfg.T_S_US / cfg.SAMPLES_PER_S   # one trace sample, in µs
# Zoom levels: 1x shows the whole trace, the others a fixed window of time.
# < and > jump a whole window, so the view always lines up with multiples of
# the window (at 3x: 0-1500, 1500-3000, 3000-4500 µs ...).
ZOOM_SPANS_US = (None, 2500, 1500, 750)   # 1x, 2x, 3x, 4x
NEXT_MESSAGE = {"level2": "LEVEL 3 UNLOCKED!", "level3": "REVIEW UNLOCKED!"}


class PowerLevelScreen(TourMixin, tk.Frame):
    LEVEL_ID = None          # "level2" / "level3"
    NOISY = False            # Level 3: noisy traces and averaging

    def __init__(self, master, app, part="a"):
        super().__init__(master, bg=C["bg"])
        self.app, self.save, self.F = app, app.save, app.fonts
        self.root = app.root
        self.part = part                         # "a" trace challenge, "b" short response
        self.sub_id = self.LEVEL_ID + part
        self.a_id, self.b_id = self.LEVEL_ID + "a", self.LEVEL_ID + "b"
        self.tag = self.sub_id[-2:].upper()      # "2A", "3B", ...
        self.rules = power_rules.LEVELS[self.LEVEL_ID]
        self.sa_max = progress.MAX_SCORES[self.b_id]
        # REVIEW: a part completed with full marks opens read-only, as it was
        # left (nothing can be changed or recorded).
        self.review = self.save.is_closed(self.sub_id)
        self.practice = self.review or self.save.is_complete(self.sub_id, real=True)
        rec = self.save.data["levels"].get(self.a_id, {})
        seed = rec.get("seed", self.save.seed) if self.review else self.save.seed
        self.target = sim.Target(sim.seed_from_student_id(str(seed)))
        self.key = "".join(str(b) for b in self.target.key_bits)
        self.new_seed = None

        # --- state of this visit ------------------------------------------------
        self.attempt = 0
        self.bit_points = 0
        self.sa_points = 0
        self.bits_done = False
        self.sa_done = False
        self.answer_draft = ""
        self.question = None                       # short-answer question (from the pool)
        self.guesses = []                       # bit strings submitted, in order
        self.bits = [0] * cfg.KEY_BITS          # the player's current key guess
        self.hints_shown = 0
        self._hint_view = 0
        self._modal_close = None
        self.tour = None
        self.zoom, self.page = 0, 0             # index into ZOOM_SPANS_US, window number
        if self.NOISY:
            self.acq = {"sum": None, "count": 0, "used": 0, "last": None}
            self.show_single = True
        else:
            self.trace = self.target.acquire_trace(cfg.L2_NOISE_SIGMA)   # one per seed
        if part == "b" or not self.practice or self.review:   # resume / show the attempt
            self.attempt = int(rec.get("attempt", 0))
            self.bit_points = int(rec.get("score", rec.get("bit_points", 0)))
            self.bits_done = bool(rec.get("bits_done", False))
            self.guesses = [str(x) for x in rec.get("guesses", [])]
        if part == "b" or self.review:
            self.bits_done = True
            self.key = rec.get("key", self.key)  # the key part A was played with
            if self.review:
                self.bits = [int(c) for c in self.key]   # the key as it was submitted

        # --- top bar ------------------------------------------------------------------
        kicker = "LEVEL %s  -  %s" % (
            self.tag, "TRACE CHALLENGE" if part == "a" else "SHORT RESPONSE")
        self.bar, right = topbar(self, self.F, kicker, "", self.app.show_menu)
        tools = tk.Frame(self.bar, bg=C["bg"])
        tools.pack(side="right", padx=(0, 14))
        self.restart_btn = RetroButton(tools, "RESTART", self.confirm_restart,
                                       kind="secondary", font=self.F["smallb"])
        self.restart_btn.grid(row=0, column=0, padx=(0, 8))
        self.help_btn = RetroButton(tools, "?  HOW TO PLAY", self.start_tour,
                                    kind="secondary", font=self.F["smallb"])
        self.help_btn.grid(row=0, column=1)
        if self.review:
            self.restart_btn.grid_remove()
        self.score_lbl = tk.Label(right, text="", bg=C["bg"], fg=C["text"], font=self.F["bodyb"])
        self.score_lbl.pack(anchor="e")
        sub = ("REVIEW: READ ONLY" if self.review else "PRACTICE: SCORE NOT RECORDED"
               if self.practice else "SEED %s" % self.save.seed)
        tk.Label(right, text=sub, bg=C["bg"], fg=C["amber"] if self.practice else C["muted"],
                 font=self.F["label"]).pack(anchor="e")

        self.stage = tk.Frame(self, bg=C["bg"])
        self.stage.pack(fill="both", expand=True)
        if part == "b":
            self.feedback = tk.Label(self)       # (retry notices go nowhere in part B)
            self.show_short_answer()
            return
        self.show_lab()
        if not self.save.flag(self.TOUR_FLAG) and not self.bits_done:
            self.after(450, self.start_tour)

    # ------------------------------------------------------------------ utils
    @property
    def TOUR_FLAG(self):
        return self.LEVEL_ID + "_tour_seen"

    def _clear(self):
        self.end_tour()
        self._close_modal()
        for w in self.stage.winfo_children():
            w.destroy()

    def _title(self, text):
        self.bar.title_lbl.config(text=text)

    def _score_text(self):
        if self.part == "a":
            return "SCORE  %d / %d" % (self.bit_points, BIT_MAX)
        return "SCORE  %d / %d" % (self.sa_points, self.sa_max)

    def _persist(self, **fields):
        if not self.practice:
            self.save.update_level(self.a_id, **fields)

    def _b_done(self):
        """Has the short response been submitted? (Unlocks the full explanation.)"""
        return self.sa_done or self.save.is_complete(self.b_id, real=True)

    def go_to_b(self):
        self.app.open_level(self.b_id)

    def _label(self, parent, text, width, fg=None, fnt=None, bg=None):
        tk.Label(parent, text=text, justify="left", wraplength=width, bg=bg or C["panel"],
                 fg=fg or C["text"], font=fnt or self.F["small"]).pack(anchor="w")

    # =========================================================================
    # View 1: the lab
    # =========================================================================
    def show_lab(self):
        self._clear()
        F = self.F
        COL_W = px(COL_W_BASE)
        self._title(self.rules["lab_title"])
        self.help_btn.grid()
        if not self.review:
            self.restart_btn.grid()
        self.score_lbl.config(text=self._score_text())

        body = tk.Frame(self.stage, bg=C["bg"])
        body.pack(fill="both", expand=True, padx=24, pady=(0, 16))

        # ---- left column: briefing, specs, objective, hints -------------------------
        left = tk.Frame(body, bg=C["bg"], width=COL_W)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        brief = panel(left, "Mission briefing", F, fill="x")
        self.t_brief = brief.outer
        self._label(brief, self.rules["brief"], COL_W - px(50))
        self._label(brief, "\nGOAL: " + self.rules["objective"], COL_W - px(50),
                    fg=C["amber_hi"])

        specs = panel(left, "Known device specs", F, fill="x", pady=(8, 0))
        self.t_specs = specs.outer
        rows = [("Square  S", "%d samples" % cfg.SAMPLES_PER_S),
                ("Multiply M", "%d samples" % cfg.SAMPLES_PER_M),
                ("Gap after each bit", "%d samples" % cfg.GAP_SAMPLES),
                ("1 sample", "%g µs" % SAMPLE_US)]
        for k, v in rows:
            row = tk.Frame(specs, bg=C["panel"])
            row.pack(fill="x", pady=1)
            tk.Label(row, text=k, bg=C["panel"], fg=C["muted"], font=F["small"]).pack(side="left")
            tk.Label(row, text=v, bg=C["panel"], fg=C["amber"], font=F["smallb"]).pack(side="right")


        # ---- right column: acquire (Level 3), submit -----------------------------------
        right = tk.Frame(body, bg=C["bg"], width=COL_W)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)
        step = 2 if self.NOISY else 1            # Level 3: step 1 is above the plot

        sub = panel(right, "%d · Submit the key" % step, F, fill="x",
                    pady=0)
        self.t_sub = sub.outer
        tk.Label(sub, text="Bit 15 first; click a box to flip it.", bg=C["panel"], fg=C["text"],
                 font=F["small"], wraplength=COL_W - px(50), justify="left").pack(anchor="w")
        grid = tk.Frame(sub, bg=C["panel"])
        grid.pack(fill="x", pady=(6, 8))
        self.bit_cells = []
        for i in range(cfg.KEY_BITS):
            r, c = divmod(i, 8)
            tk.Label(grid, text=str(cfg.KEY_BITS - 1 - i), bg=C["panel"], fg=C["muted"],
                     font=font(7)).grid(row=2 * r, column=c, pady=(4 if r else 0, 0))
            cell = tk.Label(grid, text="0", width=2, bg=C["inset"], fg=C["dim"],
                            font=F["stat"], cursor="hand2", highlightthickness=2,
                            highlightbackground=C["border"])
            cell.grid(row=2 * r + 1, column=c, padx=1, ipady=1)
            cell.bind("<Button-1>", lambda e, i=i: self.flip_bit(i))
            self.bit_cells.append(cell)
            grid.grid_columnconfigure(c, weight=1)
        self.submit_btn = RetroButton(sub, "SUBMIT KEY", self.submit_bits, kind="blue",
                                      font=F["btn"], sound=None)
        self.submit_btn.pack(fill="x")
        att = tk.Frame(sub, bg=C["panel"])
        att.pack(fill="x", pady=(8, 0))
        tk.Label(att, text="Attempts", bg=C["panel"], fg=C["muted"], font=F["small"]).pack(side="left")
        self.pips = Pips(att, g.MAX_ATTEMPTS)
        self.pips.pack(side="right")
        self.worth_lbl = tk.Label(sub, text="", bg=C["panel"], fg=C["muted"], font=F["small"],
                                  anchor="w", justify="left")
        self.worth_lbl.pack(fill="x", pady=(4, 0))
        self.feedback = tk.Label(sub, text="", bg=C["panel"], font=F["smallb"],
                                 wraplength=COL_W - px(50), justify="left", anchor="w")
        self.feedback.pack(fill="x", pady=(4, 0))
        self.explain_btn = RetroButton(sub, "", self.show_explanation, kind="secondary",
                                       font=F["small"])

        # hints, under the submit box (as in Level 1)
        self.hint_panel = panel(right, "Stuck?", F, fill="x", pady=(8, 0))
        self.t_hint = self.hint_panel.outer
        self.hint_text = tk.Label(self.hint_panel, text="Hints help you find the method. "
                                  "They don't cost points.", bg=C["panel"], fg=C["muted"],
                                  font=F["small"], wraplength=COL_W - px(50), justify="left",
                                  anchor="w")
        self.hint_text.pack(fill="x")
        self.hint_btn = RetroButton(self.hint_panel, "", self.next_hint, kind="secondary",
                                    font=F["small"])
        self.hint_btn.pack(fill="x", pady=(8, 0))
        self.next_btn = RetroButton(right, "", self.go_to_b, font=F["btn"])

        # ---- centre: view controls + the scope ------------------------------------------
        mid = tk.Frame(body, bg=C["bg"])
        mid.pack(side="left", fill="both", expand=True, padx=14)
        if self.NOISY:
            self._build_acquire(mid)
        tools = tk.Frame(mid, bg=C["bg"])
        tools.pack(fill="x", pady=(0, 8))
        for text, cmd in (("ALL", lambda: self.set_zoom(0)), (">", lambda: self.pan_view(1)),
                          ("<", lambda: self.pan_view(-1)), ("+", lambda: self.set_zoom(self.zoom + 1)),
                          ("-", lambda: self.set_zoom(self.zoom - 1))):
            RetroButton(tools, text, cmd, kind="secondary", font=F["smallb"]).pack(
                side="right", padx=(6, 0))
        self.zoom_lbl = tk.Label(tools, text="ZOOM 1x", bg=C["bg"], fg=C["muted"],
                                 font=F["label"])
        self.zoom_lbl.pack(side="right")

        scope_outer = tk.Frame(mid, bg=C["border"])
        scope_outer.pack(fill="both", expand=True)
        self.t_scope = scope_outer
        scope = tk.Frame(scope_outer, bg=C["inset"])
        scope.pack(fill="both", expand=True, padx=3, pady=3)
        self.fig = Figure(figsize=(7, 5), dpi=100 * retro.UI["scale"], facecolor=C["inset"])
        self.ax = self.fig.add_subplot(1, 1, 1)
        self.fig.subplots_adjust(left=0.11, right=0.97, top=0.92, bottom=0.11)
        self.canvas = FigureCanvasTkAgg(self.fig, master=scope)
        self.canvas.get_tk_widget().configure(bg=C["inset"], highlightthickness=0)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=4, pady=4)

        if self.bits_done and self.guesses:
            self.bits = [int(b) for b in self.guesses[-1]]
        self._refresh()

    def _build_acquire(self, mid):
        """Level 3: the acquisition controls, a compact strip above the plot
        (the right column holds the submit box and the hints)."""
        F = self.F
        acq = panel(mid, "1 · Acquire traces", F, fill="x", pady=(0, 8))
        self.t_acq = acq.outer
        self.n_var = tk.IntVar(value=10)
        row1 = tk.Frame(acq, bg=C["panel"])
        row1.pack(fill="x")
        tk.Label(row1, text="Traces per batch (1-%d)" % cfg.L3_MAX_PER_BATCH, bg=C["panel"],
                 fg=C["text"], font=F["small"]).pack(side="left")
        tk.Label(row1, textvariable=self.n_var, bg=C["panel"], fg=C["amber"], width=3,
                 font=F["stat"]).pack(side="right")
        tk.Scale(row1, from_=1, to=cfg.L3_MAX_PER_BATCH, orient="horizontal",
                 variable=self.n_var, showvalue=0, bg=C["amber"], troughcolor=C["inset"],
                 highlightthickness=0, bd=0, width=16, activebackground=C["amber_hi"],
                 sliderrelief="raised", sliderlength=26).pack(
            side="left", fill="x", expand=True, padx=(12, 8))
        row2 = tk.Frame(acq, bg=C["panel"])
        row2.pack(fill="x", pady=(6, 0))
        self.acq_btn = RetroButton(row2, "> ACQUIRE", self.acquire, font=F["btn"])
        self.acq_btn.pack(side="left")
        RetroButton(row2, "CLEAR AVERAGE", self.clear_average, kind="secondary",
                    font=F["small"]).pack(side="left", padx=(8, 0))
        self.single_btn = RetroButton(row2, "", self.toggle_single, kind="secondary",
                                      font=F["small"])
        self.single_btn.pack(side="left", padx=(8, 0))
        self.dev_lbl = tk.Label(row2, text="", bg=C["panel"], fg=C["amber"], font=F["smallb"])
        self.dev_lbl.pack(side="right")

    # ------------------------------------------------------------ lab: actions
    def flip_bit(self, i):
        if self.bits_done:
            return
        audio.play("click")
        self.bits[i] ^= 1
        self._refresh_bits()

    def _refresh_bits(self):
        for b, cell in zip(self.bits, self.bit_cells):
            cell.config(text=str(b), fg=C["amber_hi"] if b else C["dim"],
                        highlightbackground=C["amber"] if b else C["border"])

    def acquire(self):
        st = self.acq
        n = min(int(self.n_var.get()), cfg.L3_MAX_TRACES - st["used"])
        if n <= 0:
            audio.play("wrong")
            return
        for _ in range(n):
            tr = self.target.acquire_trace(cfg.L3_NOISE_SIGMA)
            st["sum"] = tr.copy() if st["sum"] is None else st["sum"] + tr
            st["count"] += 1
            st["used"] += 1
            st["last"] = tr
        self._refresh()

    def clear_average(self):
        st = self.acq                              # the trace budget is NOT refunded
        st["sum"], st["count"], st["last"] = None, 0, None
        self._refresh()

    def toggle_single(self):
        self.show_single = not self.show_single
        self._refresh()

    def _trace_us(self):
        """Length of the trace on screen, in µs."""
        n = len(self.target._clean[False])
        return (n - 1) * SAMPLE_US

    def _span(self):
        return ZOOM_SPANS_US[self.zoom] or self._trace_us()

    def set_zoom(self, z):
        z = max(0, min(len(ZOOM_SPANS_US) - 1, z))
        centre = (self.page + 0.5) * self._span()       # keep the middle of the view
        if self.zoom == 0:
            centre = 0.0                                # from the whole trace: start left
        self.zoom = z
        self.page = int(centre // self._span()) if z else 0
        self._clamp_pan()
        self._draw()

    def pan_view(self, d):
        self.page += d                                  # a whole window per click
        self._clamp_pan()
        self._draw()

    def _clamp_pan(self):
        last = max(0, int(np.ceil(self._trace_us() / self._span())) - 1)
        self.page = max(0, min(last, self.page))
        self.zoom_lbl.config(text="ZOOM %dx" % (self.zoom + 1))   # the axis shows the µs

    def submit_bits(self):
        if self.bits_done:
            return
        if self.NOISY and not self.acq["count"]:
            audio.play("wrong")
            self.feedback.config(fg=C["warn"], text="Acquire some traces first.")
            return
        guess = "".join(map(str, self.bits))
        if guess in self.guesses:
            audio.play("wrong")
            self.feedback.config(fg=C["warn"],
                                 text="Already tried this key - not counted. Change some bits.")
            return
        self.attempt += 1
        self.guesses.append(guess)
        right = guess == self.key
        audio.play("correct" if right else "wrong")
        if right:
            self.bit_points = g.points_for_attempt(self.attempt)
            self.bits_done = True
            self.feedback.config(fg=C["good"], text="CORRECT!  +%d points" % self.bit_points)
        elif self.attempt >= g.MAX_ATTEMPTS:
            self.bits_done = True
            self.feedback.config(fg=C["bad"], text="INCORRECT. No attempts left.")
        else:
            msg = "INCORRECT. Try again."
            if self.attempt < len(self.rules["hints"]):
                msg += "  Hint %d unlocked." % (self.attempt + 1)
            self.feedback.config(fg=C["bad"], text=msg)
        self._persist(attempt=self.attempt, bits_done=self.bits_done,
                      bit_points=self.bit_points, guesses=list(self.guesses))
        if self.bits_done:
            self._finish_trace()
        self._refresh()

    def _finish_trace(self):
        """Part A is over: record it, then offer the way on (part B) or a new try."""
        solved = self.bit_points > 0
        if not self.practice:
            if solved:
                self.save.mark_complete(self.a_id, attempt=self.attempt, bits_done=True,
                                        guesses=list(self.guesses), key=self.key,
                                        seed=self.save.seed,
                                        score=self.bit_points, max_score=BIT_MAX)
            else:                                  # all 3 wrong: new seed, replay part A
                self.new_seed = self.save.fail_level(self.a_id, 0, BIT_MAX)
        F = self.F
        if solved:
            body, close = self._modal("LEVEL %s COMPLETE" % self.tag,
                                      "Trace challenge: %d / %d points"
                                      % (self.bit_points, BIT_MAX), width=560)
            text = ("Full marks!" if self.bit_points == BIT_MAX else
                    "Solved on attempt %d. You can retry Level %s from the main menu for "
                    "full points (that scrambles the seed)." % (self.attempt, self.tag))
            if self.save.made_up(self.LEVEL_ID) and not self.practice:
                text += ("\n\nLevel %s is now complete: with your Level %sB points the "
                         "level total is %s, enough to pass."
                         % (self.tag[0], self.tag[0], self.save.score_text(self.LEVEL_ID)))
            else:
                text += ("\n\nNext: Level %sB - explain your reasoning in writing."
                         % self.tag[0])
        else:
            body, close = self._modal("LEVEL %s FAILED" % self.tag,
                                      "Trace challenge: 0 / %d points" % BIT_MAX, width=560)
            text = "All 3 attempts were wrong."
            if self.new_seed:
                text += (" Your tampering has scrambled the seed (new seed: %s), so the "
                         "lock now has a different key." % self.new_seed)
        if self.practice:
            text += "\n\n(Practice run: your record was not changed.)"
        tk.Label(body, text=text, bg=C["panel2"], fg=C["text"], font=F["small"],
                 wraplength=px(500), justify="left").pack(anchor="w", pady=(0, 14))
        row = tk.Frame(body, bg=C["panel2"])
        row.pack(fill="x")
        if solved:
            RetroButton(row, "CONTINUE TO LEVEL %sB >" % self.tag[0], self.go_to_b,
                        font=F["btn"]).pack(side="right")
            RetroButton(row, "STAY HERE", close, kind="secondary",
                        font=F["btn"]).pack(side="right", padx=(0, 10))
        else:
            RetroButton(row, "TRY AGAIN", self.restart, font=F["btn"]).pack(side="right")
            RetroButton(row, "BACK TO MENU", lambda: self.app.show_menu(
                message=self.app.fail_message(self.a_id, self.new_seed), seconds=6),
                kind="secondary", font=F["btn"]).pack(side="right", padx=(0, 10))

    # ------------------------------------------------------------- lab: hints
    def _hint_available(self):
        return g.hint_unlocked(self.hints_shown, self.attempt)

    def next_hint(self):
        hints = self.rules["hints"]
        if self.hints_shown >= len(hints) or not self._hint_available():
            return
        self.hints_shown += 1
        self._hint_view = self.hints_shown - 1
        self.hint_text.config(text="%d.  %s" % (self.hints_shown, hints[self._hint_view]),
                              fg=C["text"])
        self._refresh_hint()

    def _refresh_hint(self):
        hints, n = self.rules["hints"], self.hints_shown
        if n >= len(hints):
            self.hint_btn.pack_forget()
        elif not self._hint_available():
            need = n - self.attempt
            self.hint_btn.config(text="HINT %d: AFTER %d MORE MISS%s"
                                      % (n + 1, need, "" if need == 1 else "ES"))
            self.hint_btn.set_enabled(False)
        else:
            self.hint_btn.config(text="SHOW HINT %d OF %d" % (n + 1, len(hints)))
            self.hint_btn.set_enabled(True)
        if n > 1:
            self.hint_text.bind("<Button-1>", lambda e: self._cycle_hint())
            self.hint_text.config(cursor="hand2")

    def _cycle_hint(self):
        hints = self.rules["hints"]
        self._hint_view = (self._hint_view + 1) % self.hints_shown
        self.hint_text.config(text="%d.  %s\n(click to see your other hints)"
                                   % (self._hint_view + 1, hints[self._hint_view]))

    # ------------------------------------------------------------ lab: refresh
    def _refresh(self):
        self.pips.set(g.MAX_ATTEMPTS - self.attempt, on="cyan", off="dim")
        if self.bits_done:
            self.worth_lbl.config(text="")
            if not self.feedback.cget("text"):
                self.feedback.config(
                    fg=C["good"] if self.bit_points else C["bad"],
                    text=("CORRECT!  +%d points" % self.bit_points) if self.bit_points
                    else "INCORRECT. No attempts left.")
            self.submit_btn.set_enabled(False)
            self.explain_btn.config(text="SEE THE ANSWER")
            if not self.explain_btn.winfo_ismapped():
                self.explain_btn.pack(fill="x", pady=(8, 0))
            self.hint_panel.outer.pack_forget()
            if self.review:
                self.next_btn.config(text="< BACK TO MENU")
                self.next_btn.command = self.app.show_menu
            elif self.bit_points:
                self.next_btn.config(text="CONTINUE: LEVEL %sB >" % self.tag[0])
                self.next_btn.command = self.go_to_b
            else:
                self.next_btn.config(text="TRY AGAIN (NEW SEED) >")
                self.next_btn.command = self.restart
            self.next_btn.pack(fill="x", pady=(12, 0))
        else:
            self.worth_lbl.config(text="Next correct answer: %d pts"
                                  % g.points_for_attempt(self.attempt + 1)
                                  + ("  ·  tried %d" % len(self.guesses) if self.guesses else ""))
            self.submit_btn.set_enabled(True)
        self._refresh_bits()
        self.score_lbl.config(text=self._score_text())
        self._refresh_hint()
        if self.NOISY:
            st = self.acq
            self.dev_lbl.config(text="%d / %d USED" % (st["used"], cfg.L3_MAX_TRACES))
            left = cfg.L3_MAX_TRACES - st["used"]
            self.acq_btn.config(text="> ACQUIRE" if left else "ALL USED")
            self.acq_btn.set_enabled(left > 0)
            self.single_btn.config(text="HIDE SINGLE" if self.show_single else "SHOW SINGLE")
        self._draw()

    def _draw(self):
        ax = self.ax
        ax.clear()
        if self.NOISY:
            st = self.acq
            title = "AVERAGE OF %d TRACE%s" % (st["count"], "" if st["count"] == 1 else "S")
        else:
            title = "ONE POWER TRACE"
        style_axes(ax, title, "time (µs)", "supply current")
        n = len(self.target._clean[False])
        x = np.arange(n) * SAMPLE_US
        if self.NOISY:
            if not st["count"]:
                ax.set_xticks([])
                ax.set_yticks([])
                ax.text(0.5, 0.5, "NO TRACES YET - PRESS  > ACQUIRE", transform=ax.transAxes,
                        ha="center", va="center", color=C["dim"], fontsize=10)
                self.canvas.draw_idle()
                return
            avg = st["sum"] / st["count"]
            if self.show_single and st["last"] is not None:
                ax.plot(x, st["last"], color=C["muted"], linewidth=0.6, alpha=0.35,
                        label="latest single trace")
            ax.plot(x, avg, color=C["cyan"], linewidth=1.8, drawstyle="steps-mid",
                    label="average of %d" % st["count"])
            ax.legend(loc="upper right", fontsize=7, facecolor=C["panel2"],
                      edgecolor=C["border"], labelcolor=C["text"])
            lo, hi = np.percentile(avg, [1, 99])
        else:
            ax.plot(x, self.trace, color=C["cyan"], linewidth=1.3, drawstyle="steps-mid")
            lo, hi = self.trace.min(), self.trace.max()
        pad = max(4.0, 0.15 * (hi - lo))
        ax.set_ylim(min(lo, 0) - pad, hi + pad)
        span = self._span()
        x0 = self.page * span
        ax.set_xlim(x0, x0 + span)
        end = x[-1]
        if self.zoom and x0 < end < x0 + span:     # zoomed in on the last window
            ax.axvspan(end, x0 + span, color=C["inset"], alpha=0.6, linewidth=0)
            ax.axvline(end, color=C["amber"], linewidth=1.4, linestyle="--")
            right = x0 + span - end > 0.12 * span        # room for the label after it?
            ax.text(end + (0.012 if right else -0.012) * span, 0.5, "TRACE\nENDS\nHERE",
                    transform=ax.get_xaxis_transform(), ha="left" if right else "right",
                    va="center", color=C["amber"], fontsize=9, fontweight="bold",
                    bbox=dict(facecolor=C["panel"], edgecolor="none", pad=2))
        self.canvas.draw_idle()

    # ------------------------------------------------------------- modals
    def _close_modal(self):
        if self._modal_close is not None:
            self._modal_close()

    def _modal(self, label, title, width=640):
        self._close_modal()
        shade = tk.Frame(self.stage, bg=C["inset"])
        shade.place(x=0, y=0, relwidth=1, relheight=1)
        box = tk.Frame(shade, bg=C["amber"])
        box.place(relx=0.5, rely=0.5, anchor="center", width=px(width))
        inner = tk.Frame(box, bg=C["panel2"])
        inner.pack(fill="both", expand=True, padx=3, pady=3)
        body = tk.Frame(inner, bg=C["panel2"])
        body.pack(fill="both", expand=True, padx=24, pady=18)
        tk.Label(body, text=label, bg=C["panel2"], fg=C["amber"],
                 font=self.F["label"]).pack(anchor="w")
        tk.Label(body, text=title, bg=C["panel2"], fg=C["text"],
                 font=self.F["h1"]).pack(anchor="w", pady=(2, 10))

        def close():
            self._modal_close = None
            try:
                shade.destroy()
            except tk.TclError:
                pass
        self._modal_close = close            # ESC closes it (see retro_game.App)
        return body, close

    def _para(self, body, text, color=None, fnt=None, pady=(0, 8)):
        tk.Label(body, text=text, bg=C["panel2"], fg=color or C["text"],
                 font=fnt or self.F["small"], wraplength=px(590), justify="left",
                 anchor="w").pack(fill="x", pady=pady)

    # ------------------------------------------------------------- the tour
    def tour_ready(self):
        return hasattr(self, "t_brief") and self.t_brief.winfo_exists()

    def _tour_steps(self):
        """The HOW TO PLAY tour (see tour.py), one card per panel."""
        if not self.NOISY:                                   # Level 2: SPA
            return [
                (None, "Welcome back, attacker",
                 "Same smart lock, new probe: this time you measure its power supply. "
                 "Every operation the chip performs shows up as a block in the power "
                 "trace.\n\nYour goal: read all 16 key bits from ONE trace."),
                (self.t_brief, "How the lock works",
                 "Every key bit starts with a square (S). A 1 bit adds a multiply (M), "
                 "which takes 1.5 times as long. So a 0 bit is one short block and a "
                 "1 bit is a square followed by a longer block."),
                (self.t_specs, "Your tools",
                 "How many samples a square, a multiply and the gap after each bit "
                 "last. Use them to tell where each bit's segment starts and ends."),
                (self.t_scope, "Read the trace",
                 "This is the power trace, left to right in time: the first segment is "
                 "bit 15. Block heights follow the data (the Hamming weight), not the key "
                 "bit, so read the LENGTHS. Use the zoom buttons above the plot (+ / -, "
                 "< > and ALL) to look closely."),
                (self.t_sub, "Submit the key",
                 "Click the 16 boxes to set each bit, then SUBMIT KEY. You get 3 "
                 "attempts, worth 3, 2 and 1 points. You'll only be told correct or "
                 "incorrect, and you can't submit the same wrong key twice."),
                (self.t_hint, "Need help?",
                 "Hints are here and don't cost points. Hint 1 is open now; hint 2 "
                 "unlocks after a wrong attempt and hint 3 after a second one. You can "
                 "replay this tour from \"How to play\" at the top."),
            ]
        return [                                             # Level 3: SNR
            (None, "Welcome back, attacker",
             "The same lock and the same power probe, but now the measurements are "
             "noisy: one trace is buried in noise as large as the signal.\n\nYour goal: "
             "read all 16 key bits from the AVERAGE of many traces."),
            (self.t_brief, "Why averaging works",
             "The lock does exactly the same work on every run, so its signal repeats. "
             "The noise is random and different every time, so averaging shrinks it "
             "and raises the signal-to-noise ratio (SNR)."),
            (self.t_specs, "Your tools",
             "How many samples a square, a multiply and the gap after each bit last, "
             "the same as in Level 2."),
            (self.t_acq, "Step 1 · Acquire",
             "Set the batch size with the slider and press ACQUIRE. You have %d "
             "traces in total. CLEAR AVERAGE starts the average again (used traces "
             "don't come back) and SHOW / HIDE SINGLE toggles the latest single trace."
             % cfg.L3_MAX_TRACES),
            (self.t_scope, "Read the average",
             "The bright line is the average of every trace so far; the faint one is "
             "the latest single trace. As the average gets cleaner, the S and S+M "
             "segments appear: read them as in Level 2. Use the zoom buttons above "
             "the plot to look closely."),
            (self.t_sub, "Step 2 · Submit the key",
             "Click the 16 boxes to set each bit, then SUBMIT KEY. You get 3 attempts, "
             "worth 3, 2 and 1 points, and you'll only be told correct or incorrect."),
            (self.t_hint, "Need help?",
             "Hints are here and don't cost points. Hint 1 is open now; hint 2 unlocks "
             "after a wrong attempt and hint 3 after a second one. You can replay this "
             "tour from \"How to play\" at the top."),
        ]

    def _key_boxes(self, parent, bg):
        """The key as 16 boxes with S / SM under each bit."""
        row = tk.Frame(parent, bg=bg)
        row.pack(anchor="w", pady=(4, 8))
        for i, b in enumerate(self.key):
            col = tk.Frame(row, bg=bg)
            col.pack(side="left", padx=2)
            tk.Label(col, text=b, width=2, bg=C["inset"], fg=C["amber_hi"] if b == "1" else C["muted"],
                     font=self.F["stat"], highlightthickness=2,
                     highlightbackground=C["amber"] if b == "1" else C["border"]).pack()
            tk.Label(col, text="SM" if b == "1" else "S", bg=bg, fg=C["muted"],
                     font=font(7)).pack()

    def show_model_answer(self):
        """Part B: the question that was answered and a model answer to it
        (nothing about the trace challenge's key)."""
        q = question_pools.answered(self.save, self.LEVEL_ID, self.question)
        body, close = self._modal("EXPLANATION", "A Model Answer")
        for text, color, fnt, pady in question_pools.model_answer_lines(q, C, self.F):
            self._para(body, text, color, fnt, pady)
        RetroButton(body, "GOT IT", close, font=self.F["btn"]).pack(anchor="e", pady=(6, 0))

    def show_explanation(self):
        """Part A: the key. Part B: the model answer."""
        if self.part == "b":
            self.show_model_answer()
            return
        if not self.bits_done:
            return
        body, close = self._modal("THE ANSWER", "The secret key")
        solved = self.bit_points > 0
        self._key_boxes(body, C["panel2"])
        self._para(body, "Your answers: %d   -   %s" % (
            len(self.guesses), "solved on attempt %d" % self.attempt if solved else "not solved"),
            C["good"] if solved else C["bad"], self.F["smallb"])
        RetroButton(body, "GOT IT", close, font=self.F["btn"]).pack(anchor="e", pady=(6, 0))

    # ------------------------------------------------------- restart / back
    def _restart_needs_new_seed(self):
        if self.new_seed:                          # failing already gave a new seed
            return False
        return not self.practice and (self.attempt > 0 or self.bits_done)

    def confirm_restart(self):
        new_seed = self._restart_needs_new_seed()
        body, close = self._modal("RESTART", "Restart Level %s?" % self.tag, width=520)
        text = "Your traces and hints will be cleared."
        if new_seed:
            text += (" Because you have already submitted a key, you will get a NEW seed: "
                     "the lock gets a different key, and your attempts start again from 3.")
        elif self.practice:
            text += " This is a practice run, so nothing in your record changes."
        tk.Label(body, text=text, bg=C["panel2"], fg=C["text"], font=self.F["small"],
                 wraplength=px(460), justify="left").pack(anchor="w", pady=(0, 14))
        row = tk.Frame(body, bg=C["panel2"])
        row.pack(fill="x")
        RetroButton(row, "RESTART", lambda: (close(), self.restart()),
                    font=self.F["btn"]).pack(side="right")
        RetroButton(row, "CANCEL", close, kind="secondary",
                    font=self.F["btn"]).pack(side="right", padx=(0, 10))

    def restart(self):
        seed = self.save.reseed() if self._restart_needs_new_seed() else None
        if seed and not self.practice:
            self.save.data["levels"].pop(self.a_id, None)
            self.save.save()
        self.app.open_level(self.a_id)
        if seed:
            self.app.screen.feedback.config(
                fg=C["warn"], text="Level restarted with a new seed (%s)." % seed)

    # =========================================================================
    # View 2: the question (short answer)
    # =========================================================================
    def show_short_answer(self):
        self._clear()
        F = self.F
        rec_b = self.save.data["levels"].get(self.b_id, {})
        if self.review:                            # the question that was answered
            self.q_index = int(rec_b.get("question", 0))
            self.question = question_pools.POOLS[self.LEVEL_ID][self.q_index]
        elif self.question is None:                # random pick, never the last one again
            self.q_index, self.question = question_pools.pick(self.save, self.LEVEL_ID)
        self._title("Explain your reasoning")
        self.help_btn.grid_remove()
        self.restart_btn.grid_remove()
        wrap = tk.Frame(self.stage, bg=C["bg"])
        wrap.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        q = panel(wrap, "Short answer", F, fill="both", expand=True)
        self.q_lbl = tk.Label(q, justify="left", wraplength=px(1000), bg=C["panel"],
                              fg=C["text"], font=F["h2"], text=self.question["question"])
        self.q_lbl.pack(anchor="w")
        if self.save.dev_mode:                     # developer mode: browse the pool
            self.dev_q_btn = question_pools.dev_cycle_button(
                q, self, self.LEVEL_ID, F, bg=C["panel"])
        tk.Label(q, text="Answer in your own words. You can submit once.", bg=C["panel"],
                 fg=C["muted"], font=F["small"]).pack(anchor="w", pady=(4, 10))
        self.answer = tk.Text(q, height=8, wrap="word", bg=C["inset"], fg=C["text"],
                              insertbackground=C["amber"], insertwidth=3, relief="flat",
                              font=font(12), padx=12, pady=10, highlightthickness=3,
                              highlightbackground=C["border"], highlightcolor=C["amber"])
        self.answer.pack(fill="both", expand=True)
        if self.answer_draft:
            self.answer.insert("1.0", self.answer_draft)
        self.answer.focus_set()
        bottom = tk.Frame(q, bg=C["panel"])
        bottom.pack(fill="x", pady=(10, 0))
        self.wc = tk.Label(bottom, text="%d words" % len(self.answer_draft.split()),
                           bg=C["panel"], fg=C["muted"], font=F["small"])
        self.wc.pack(side="left")
        self.sa_submit = RetroButton(bottom, "SUBMIT EXPLANATION", self.submit_answer,
                                     kind="blue", font=F["btn"], sound=None)
        self.sa_submit.pack(side="right")
        self.answer.bind("<KeyRelease>", lambda e: self.wc.config(
            text="%d words" % len(self.answer.get("1.0", "end").split()), fg=C["muted"]))
        self.sa_result = tk.Frame(q, bg=C["panel"])
        self.sa_result.pack(fill="x", pady=(12, 0))
        if self.review:                            # show the submitted answer, marked
            self.answer.insert("1.0", rec_b.get("answer", "(Your answer was not saved.)"))
            self.submit_answer(force=True)
            self.wc.config(text="Your submitted answer (read only).")
            self.sa_submit.pack_forget()

    def submit_answer(self, force=False):
        text = self.answer.get("1.0", "end").strip()
        if len(text.split()) < 12 and not force:
            audio.play("wrong")
            self.wc.config(text="Please write at least a couple of full sentences.",
                           fg=C["warn"])
            return
        F = self.F
        self.sa_done = True
        self.answer_draft = ""
        self.sa_submit.set_enabled(False)
        if getattr(self, "dev_q_btn", None) is not None:
            self.dev_q_btn.destroy()
        self.answer.config(state="disabled", fg=C["muted"])
        results = question_pools.score(self.question, text)
        pts = self.question["points"]
        question_pools.release(self.save, self.LEVEL_ID)   # next time: a different one
        self.sa_points = sum(pts[rid] for rid, met, _, _ in results if met)
        self.score_lbl.config(text=self._score_text())
        self.passed = progress.passed(self.sa_points, self.sa_max)
        if not self.review:
            audio.play("correct" if self.passed else "wrong")
        if not self.practice:                      # part B is now scored
            if self.passed:
                self.save.mark_complete(self.b_id, score=self.sa_points,
                                        max_score=self.sa_max, answer=text,
                                        question=self.q_index)
            else:                                  # failed: a new question next time
                self.save.fail_level(self.b_id, self.sa_points, self.sa_max)
                self.save.update_level(self.b_id, question=self.q_index)

        self.answer.config(height=4)           # make room for the result and buttons
        tk.Label(self.sa_result, text="Explanation: %d / %d points"
                 % (self.sa_points, self.sa_max),
                 bg=C["panel"], fg=C["text"], font=F["h2"]).pack(anchor="w", pady=(0, 6))
        for rid, met, desc, hint in results:
            row = tk.Frame(self.sa_result, bg=C["panel"])
            row.pack(fill="x", pady=2)
            tk.Label(row, text="[+%d]" % (pts[rid] if met else 0), bg=C["panel"],
                     fg=C["good"] if met else C["bad"], font=F["bodyb"]).pack(
                side="left", padx=(0, 8))
            tk.Label(row, text=desc if met else "Missing - hint: %s" % hint, bg=C["panel"],
                     fg=C["text"] if met else C["muted"], font=F["body"], anchor="w",
                     justify="left", wraplength=px(960)).pack(side="left", fill="x")
        if self.sa_points < self.sa_max and not self.review:   # not full marks: retry here
            top = tk.Frame(self.sa_result, bg=C["panel"])
            top.pack(fill="x", pady=(10, 0))
            RetroButton(top, "TRY AGAIN", self.confirm_try_again, kind="blue",
                        font=F["btn"]).pack(side="right")
        row = tk.Frame(self.sa_result, bg=C["panel"])
        row.pack(fill="x", pady=(10, 0))
        RetroButton(row, "FINISH LEVEL >", self.show_results, font=F["btn"]).pack(side="right")
        RetroButton(row, "SEE FULL EXPLANATION", self.show_explanation, kind="secondary",
                    font=F["btn"]).pack(side="right", padx=(0, 10))

    # =========================================================================
    # View 3: results
    # =========================================================================
    def confirm_try_again(self):
        """Short response without full marks: start it again right here, with a
        different question (same as the menu's retry arrow)."""
        body, close = self._modal("TRY AGAIN", "Retry this short response?", width=520)
        tk.Label(body, text="This will erase your previous attempt. You will get a "
                 "different question.", bg=C["panel2"], fg=C["text"], font=self.F["small"],
                 wraplength=px(460), justify="left").pack(anchor="w", pady=(0, 14))
        row = tk.Frame(body, bg=C["panel2"])
        row.pack(fill="x")
        RetroButton(row, "TRY AGAIN", lambda: (close(), self.try_again()),
                    font=self.F["btn"]).pack(side="right")
        RetroButton(row, "CANCEL", close, kind="secondary",
                    font=self.F["btn"]).pack(side="right", padx=(0, 10))

    def try_again(self):
        if not self.practice:
            self.save.retry(self.b_id)
        self.app.open_level(self.b_id)

    def show_results(self):
        self._clear()
        F = self.F
        passed = getattr(self, "passed", True)
        a_res = self.save.result(self.a_id)
        a_pts = a_res[0] if a_res else 0
        total = a_pts + self.sa_points
        b_tag = self.tag[0] + "B"
        self._title("Level %s complete" % b_tag if passed else "Level %s failed" % b_tag)
        self.help_btn.grid_remove()
        self.restart_btn.grid_remove()
        wrap = tk.Frame(self.stage, bg=C["bg"])
        wrap.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        top = tk.Frame(wrap, bg=C["bg"])
        top.pack(fill="x")
        need = int(-(-progress.PASS_FRACTION * self.sa_max // 1))
        cards = [("%sA Trace challenge" % self.tag[0], "%d / %d" % (a_pts, BIT_MAX),
                  "solved on attempt %d" % self.attempt if a_pts and self.attempt
                  else ("solved" if a_pts else "not solved yet")),
                 ("%s Short response" % b_tag, "%d / %d" % (self.sa_points, self.sa_max),
                  "PASSED" if passed else "FAILED - %d needed to pass" % need),
                 ("Level total", "%d / %d" % (total, progress.MAX_SCORES[self.LEVEL_ID]),
                  "LEVEL COMPLETE" if self.save.is_complete(self.LEVEL_ID) else "")]
        for i, (title, val, sub) in enumerate(cards):
            outer = tk.Frame(top, bg=C["border"])
            outer.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 12, 0))
            top.grid_columnconfigure(i, weight=1, uniform="r")
            inner = tk.Frame(outer, bg=C["panel"])
            inner.pack(fill="both", expand=True, padx=3, pady=3)
            tk.Label(inner, text=title.upper(), bg=C["panel"], fg=C["muted"],
                     font=F["label"]).pack(anchor="w", padx=16, pady=(12, 0))
            tk.Label(inner, text=val, bg=C["panel"], fg=C["amber"] if i == 2 else C["text"],
                     font=F["big"]).pack(anchor="w", padx=16)
            tk.Label(inner, text=sub, bg=C["panel"],
                     fg=C["muted"] if i != 1 else (C["good"] if passed else C["bad"]),
                     font=F["small"]).pack(anchor="w", padx=16, pady=(0, 12))
        made_up = not passed and not self.practice and self.save.made_up(self.LEVEL_ID)
        if made_up:
            ok = panel(wrap, "Level %s passed" % self.tag[0], F, fill="x", pady=(16, 0),
                       accent="good")
            tk.Label(ok, text="Level %s is below %d of %d on its own, but your Level %s "
                     "points make up the difference: the level total of %s is enough to "
                     "pass. You can still try Level %s again for more points."
                     % (b_tag, need, self.sa_max, self.tag[0] + "A",
                        self.save.score_text(self.LEVEL_ID), b_tag), bg=C["panel"],
                     fg=C["text"], font=F["body"], justify="left",
                     wraplength=px(1060)).pack(anchor="w")
        elif not passed:
            fail = panel(wrap, "Level %s failed" % b_tag, F, fill="x", pady=(16, 0),
                         accent="bad")
            note = ("You need at least %d of %d points to pass - or a level total of at "
                    "least 7 of 10, so more points in Level %s also help. Press TRY AGAIN "
                    "for a different question." % (need, self.sa_max, self.tag[0] + "A"))
            if self.practice:
                note += " (Practice run: your record was not changed.)"
            tk.Label(fail, text=note, bg=C["panel"], fg=C["text"], font=F["body"],
                     justify="left", wraplength=px(1060)).pack(anchor="w")
        reveal = panel(wrap, "The key you were attacking", F, fill="x", pady=(16, 0))
        self._key_boxes(reveal, C["panel"])
        tk.Label(reveal, text=self.rules["explanation"][-1], bg=C["panel"], fg=C["muted"],
                 font=F["body"], justify="left", wraplength=px(1060)).pack(anchor="w")

        if self.sa_points < self.sa_max and not self.review:   # not full marks: retry here
            again = tk.Frame(wrap, bg=C["bg"])
            again.pack(fill="x", pady=(16, 0))
            RetroButton(again, "TRY AGAIN", self.confirm_try_again, kind="blue",
                        font=F["btn"]).pack(side="right")
        btns = tk.Frame(wrap, bg=C["bg"])
        btns.pack(fill="x", pady=(10 if self.sa_points < self.sa_max and not self.review
                                    else 16, 0))
        if self.practice:
            back = lambda: self.app.show_menu()
        elif passed or made_up:
            back = lambda: self.app.show_menu(
                message=NEXT_MESSAGE[self.LEVEL_ID] if self.save.is_complete(self.LEVEL_ID)
                else "LEVEL %s PASSED!" % b_tag)
        else:
            back = lambda: self.app.show_menu(
                message=self.app.fail_message(self.b_id), seconds=6)
        RetroButton(btns, "BACK TO MENU", back, font=F["btn"]).pack(side="right")
        RetroButton(btns, "SEE FULL EXPLANATION", self.show_explanation, kind="secondary",
                    font=F["btn"]).pack(side="right", padx=(0, 10))

    def destroy(self):
        self._close_modal()
        super().destroy()


class Level2Screen(PowerLevelScreen):
    LEVEL_ID = "level2"
    NOISY = False


class Level3Screen(PowerLevelScreen):
    LEVEL_ID = "level3"
    NOISY = True
