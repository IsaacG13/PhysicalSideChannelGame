"""
screen_level1.py -- Level 1: Timing attack, in the retro style.

The game logic is NOT in this file. It is reused from game_with_hints.py:
    TimingSimulator   the lock's timing model (key, jitter, batches of runs)
    score_short_answer  the rubric check for the written explanation
    HINTS / points_for_attempt / MIN_RUNS / ...   the rules and constants
so changing a rule there (jitter, t_S, hints, rubric words) changes it here.
This file only draws the screens and talks to the save file.

The level has two parts, played and scored separately (progress.SUBLEVELS):
    Level 1A  trace challenge: the lab (measure + submit the bit count), 3 pts
    Level 1B  short response:  explain it in writing (question_pools.py), 7 pts
Solving 1A (on any attempt) moves straight on to 1B. A part that was not
done perfectly can be retried from the main menu's level pop-up.

Lab rules (numbers live in game_with_hints.py):
  * at most MAX_BATCHES batches of runs; the plot's colour key (legend) can be
    hidden / shown with the KEY button above the plot
  * a wrong number can't be submitted twice: repeating it is refused and does
    not use up an attempt
  * hint 1 is open from the start; hint 2 unlocks after 1 wrong attempt, hint 3
    after 2 (g.hint_unlocked)
  * once the bit-count puzzle is over, "See the answer" shows the correct
    count. The full explanation (WHY timing works, worked out from the player's
    own measurements) only unlocks after the written explanation is submitted,
    so it can't be copied into the short answer.
  * RESTART (top bar) starts over. In a scored run where an attempt was
    already used, restarting gives a NEW seed, so it can't be used to brute-force
    the key. The short-answer view has a BACK button to return to the lab.

The player's seed picks the key: TimingSimulator is seeded with the saved seed.

Saving (progress.py)
  * after every bit-count submission the attempts used are saved, so leaving
    and coming back cannot reset the "3 attempts" limit
  * 1A is scored when the bit count is solved (3 / 2 / 1 points for attempt
    1 / 2 / 3) or all 3 attempts are wrong: that fails 1A and gives the player
    a NEW seed (new key)
  * 1B is scored when the answer is submitted (7 points); 70%
    (progress.PASS_FRACTION) passes, less fails and the next try gets a
    different question
  * Level 2 unlocks when 1A and 1B are both passed
  * a completed part can be replayed as PRACTICE; practice never changes the
    saved record or score

Scores are kept in the save file (score / max_score) and shown on the menu.

TINKER: layout numbers (column widths, paddings) are near the top of
show_lab(). Tour text is in _tour_steps().
"""

import tkinter as tk

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import audio
import game_with_hints as g
import progress
import question_pools
import retro
from retro import C, Pips, RetroButton, font, panel, px, style_axes, topbar

BIT_MAX = g.points_for_attempt(1)            # 3 points for the bit count
SA_MAX = progress.MAX_SCORES["level1b"]      # 7 for the written answer
COL_W_BASE = 290            # width of the left and right columns (96-DPI pixels)


class Level1Screen(tk.Frame):
    def __init__(self, master, app, part="a"):
        super().__init__(master, bg=C["bg"])
        self.app, self.save, self.F = app, app.save, app.fonts
        self.root = app.root
        self.part = part                           # "a" trace challenge, "b" short response
        self.sub_id = "level1" + part
        # REVIEW: a part completed with full marks opens read-only, as it was
        # left (nothing can be changed or recorded). It is a practice run that
        # also shows the finished attempt.
        self.review = self.save.is_closed(self.sub_id)
        self.practice = self.review or self.save.is_complete(self.sub_id, real=True)
        rec = self.save.data["levels"].get("level1a", {})
        seed = rec.get("seed", self.save.seed) if self.review else self.save.seed
        self.sim = g.TimingSimulator(student_id=str(seed))
        self.new_seed = None

        # --- state of this visit --------------------------------------------
        self.times = np.empty(0)
        self.batch_ids = np.empty(0, dtype=int)
        self.n_batches = 0
        self.attempt = 0
        self.bit_points = 0
        self.sa_points = 0
        self.bits_done = False
        self.sa_done = False                       # written explanation submitted?
        self.answer_draft = ""                     # kept when going back to the lab
        self.question = None                       # short-answer question (from the pool)
        self.hints_shown = 0
        self.guesses = []                          # every number submitted, in order
        self.show_key = not self.save.flag("level1_hide_key")
        self.tour = None
        self._modal_close = None
        self._hint_view = 0
        if part == "b" or not self.practice or self.review:   # resume / show the attempt
            self.attempt = int(rec.get("attempt", 0))
            self.bit_points = int(rec.get("score", rec.get("bit_points", 0)))
            self.bits_done = bool(rec.get("bits_done", False))
            self.guesses = [int(x) for x in rec.get("guesses", [])]
        if part == "b" or self.review:
            self.bits_done = True
            self.ones = int(rec.get("ones", self.sim.ones))   # the key 1A was played with
        else:
            self.ones = self.sim.ones

        # --- frame: top bar + a stage that is swapped between views ------------
        kicker = ("LEVEL 1A  -  TRACE CHALLENGE" if part == "a"
                  else "LEVEL 1B  -  SHORT RESPONSE")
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
        if part == "a":
            self.show_lab()
        else:
            self.feedback = tk.Label(self)          # (retry notices go nowhere in 1B)
            self.show_short_answer()

    # ------------------------------------------------------------------ utils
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
        return "SCORE  %d / %d" % (self.sa_points, SA_MAX)

    def _persist(self, **fields):
        if not self.practice:
            self.save.update_level("level1a", **fields)

    def _b_done(self):
        """Has the short response been submitted? (Unlocks the full explanation.)"""
        return self.sa_done or self.save.is_complete("level1b", real=True)

    def go_to_b(self):
        self.app.open_level("level1b")

    # =========================================================================
    # View 1: the lab
    # =========================================================================
    def show_lab(self):
        self._clear()
        F = self.F
        COL_W = px(COL_W_BASE)
        self._title("Count the 1 bits in the secret key")
        self.help_btn.grid()
        if not self.review:
            self.restart_btn.grid()
        self.score_lbl.config(text=self._score_text())

        body = tk.Frame(self.stage, bg=C["bg"])
        body.pack(fill="both", expand=True, padx=24, pady=(0, 16))

        # ---- left column: briefing, specs, objective ----------------------------
        left = tk.Frame(body, bg=C["bg"], width=COL_W)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        brief = panel(left, "Mission briefing", F, fill="x")
        self.t_brief = brief.outer
        tk.Label(brief, justify="left", wraplength=COL_W - px(50), bg=C["panel"], fg=C["text"],
                 font=F["small"], text=(
                     "The SmartLock MCU unlocks by computing a modular exponentiation "
                     "with a secret 16-bit exponent, using square-and-multiply.\n\n"
                     "For every key bit it squares (S). When the bit is 1 it also "
                     "multiplies (M).\n\n"
                     "You can't see the key or the code, but you can time the device. "
                     "Each run has random clock jitter, so a single measurement isn't "
                     "reliable.")).pack(anchor="w")

        specs = panel(left, "Known device specs", F, fill="x", pady=(8, 0))
        self.t_specs = specs.outer
        for k, v in [("Key length", "%d bits" % g.KEY_BITS),
                     ("Square  t_S", "%.1f µs" % g.T_S_US),
                     ("Multiply t_M", "1.5 × t_S"),
                     ("Jitter", "random")]:
            row = tk.Frame(specs, bg=C["panel"])
            row.pack(fill="x", pady=2)
            tk.Label(row, text=k, bg=C["panel"], fg=C["muted"], font=F["small"]).pack(side="left")
            tk.Label(row, text=v, bg=C["panel"], fg=C["amber"], font=F["smallb"]).pack(side="right")

        goal = panel(left, "Objective", F, fill="x", pady=(8, 0))
        tk.Label(goal, justify="left", wraplength=COL_W - px(50), bg=C["panel"], fg=C["text"],
                 font=F["small"],
                 text="Collect timing measurements and work out how many of the "
                      "16 key bits are 1. You have 3 attempts.").pack(anchor="w")

        # ---- right column: measure, submit, hints ---------------------------------
        right = tk.Frame(body, bg=C["bg"], width=COL_W)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        meas = panel(right, "1 · Measure", F, fill="x")
        self.t_meas = meas.outer
        self.runs_var = tk.IntVar(value=30)
        hdr = tk.Frame(meas, bg=C["panel"])
        hdr.pack(fill="x")
        tk.Label(hdr, text="Runs per batch (%d-%d)" % (g.MIN_RUNS, g.MAX_RUNS),
                 bg=C["panel"], fg=C["text"], font=F["small"]).pack(side="left")
        tk.Label(hdr, textvariable=self.runs_var, bg=C["panel"], fg=C["amber"],
                 font=F["stat"]).pack(side="right")
        tk.Scale(meas, from_=g.MIN_RUNS, to=g.MAX_RUNS, orient="horizontal",
                 variable=self.runs_var, showvalue=0, bg=C["amber"], troughcolor=C["inset"],
                 highlightthickness=0, bd=0, width=16, activebackground=C["amber_hi"],
                 sliderrelief="raised", sliderlength=26, length=COL_W - px(50)).pack(fill="x", pady=(8, 2))
        self.run_btn = RetroButton(meas, "> RUN BATCH", self.run_batch, font=F["btn"])
        self.run_btn.pack(fill="x", pady=(8, 6))
        RetroButton(meas, "CLEAR MEASUREMENTS", self.clear_runs, kind="secondary",
                    font=F["small"]).pack(fill="x")

        sub = panel(right, "2 · Submit", F, fill="x", pady=(8, 0))
        self.t_sub = sub.outer
        tk.Label(sub, text="Number of 1 bits in the key", bg=C["panel"], fg=C["text"],
                 font=F["small"]).pack(anchor="w")
        rowf = tk.Frame(sub, bg=C["panel"])
        rowf.pack(fill="x", pady=(6, 8))
        self.guess_var = tk.StringVar(value="")
        self.guess = tk.Spinbox(rowf, from_=0, to=g.KEY_BITS, textvariable=self.guess_var,
                                width=4, font=F["stat"], bg=C["inset"], fg=C["amber_hi"],
                                buttonbackground=C["panel2"], relief="flat",
                                insertbackground=C["amber"], highlightthickness=2,
                                highlightbackground=C["border"], highlightcolor=C["amber"],
                                justify="center")
        self.guess.pack(side="left", ipady=3)
        self.guess_var.set("")
        tk.Label(rowf, text=" / %d" % g.KEY_BITS, bg=C["panel"], fg=C["muted"],
                 font=F["stat"]).pack(side="left")
        self.guess.bind("<Return>", lambda e: self.submit_bits())

        self.submit_btn = RetroButton(sub, "SUBMIT ANSWER", self.submit_bits, kind="blue", sound=None,
                                      font=F["btn"])
        self.submit_btn.pack(fill="x")
        att = tk.Frame(sub, bg=C["panel"])
        att.pack(fill="x", pady=(8, 0))
        tk.Label(att, text="Attempts", bg=C["panel"], fg=C["muted"],
                 font=F["small"]).pack(side="left")
        self.pips = Pips(att, g.MAX_ATTEMPTS)
        self.pips.pack(side="right")
        self.worth_lbl = tk.Label(sub, text="", bg=C["panel"], fg=C["muted"], font=F["small"],
                                  anchor="w")
        self.worth_lbl.pack(fill="x", pady=(4, 0))
        self.feedback = tk.Label(sub, text="", bg=C["panel"], font=F["smallb"],
                                 wraplength=COL_W - px(50), justify="left", anchor="w")
        self.feedback.pack(fill="x", pady=(4, 0))
        self.explain_btn = RetroButton(sub, "", self.show_explanation, kind="secondary",
                                       font=F["small"])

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

        # ---- centre: statistics and plots ------------------------------------------
        mid = tk.Frame(body, bg=C["bg"])
        mid.pack(side="left", fill="both", expand=True, padx=14)

        stats = tk.Frame(mid, bg=C["bg"])
        stats.pack(fill="x", pady=(0, 10))
        self.t_stats = stats
        self.stat_lbls = {}
        # The unit goes in the title so the numbers always fit their boxes.
        # (Titles are typed in capitals by hand: calling .upper() would turn the
        # unit "µs" into a capital Greek Mu, which looks like "MS" = milliseconds.)
        for i, (key, title) in enumerate([("n", "RUNS"), ("mean", "MEAN (µs)"),
                                          ("std", "STD DEV (µs)"), ("sem", "STD ERR (µs)")]):
            outer = tk.Frame(stats, bg=C["border"])
            outer.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            stats.grid_columnconfigure(i, weight=1, uniform="s")
            inner = tk.Frame(outer, bg=C["panel"])
            inner.pack(fill="both", expand=True, padx=3, pady=3)
            tk.Label(inner, text=title, bg=C["panel"], fg=C["muted"],
                     font=F["label"]).pack(anchor="w", padx=10, pady=(7, 0))
            v = tk.Label(inner, text="—", bg=C["panel"], fg=C["text"], font=F["stat"])
            v.pack(anchor="w", padx=10, pady=(1, 7))
            self.stat_lbls[key] = v

        scope_outer = tk.Frame(mid, bg=C["border"])
        scope_outer.pack(fill="both", expand=True)
        self.t_scope = scope_outer
        scope = tk.Frame(scope_outer, bg=C["inset"])
        scope.pack(fill="both", expand=True, padx=3, pady=3)
        self.fig = Figure(figsize=(7, 5), dpi=100 * retro.UI["scale"], facecolor=C["inset"])
        self.ax_runs = self.fig.add_subplot(2, 1, 1)
        self.ax_hist = self.fig.add_subplot(2, 1, 2)
        self.fig.subplots_adjust(left=0.11, right=0.97, top=0.93, bottom=0.1, hspace=0.5)
        self.canvas = FigureCanvasTkAgg(self.fig, master=scope)
        self.canvas.get_tk_widget().configure(bg=C["inset"], highlightthickness=0)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=4, pady=4)
        # show / hide the batch colour key; sits over the plot's top-right corner
        self.key_btn = RetroButton(scope, "", self.toggle_key, kind="secondary",
                                   font=F["label"])
        self.key_btn.config(padx=8, pady=2)
        self.key_btn.place(relx=1.0, x=-px(10), y=px(6), anchor="ne")
        self._refresh_key_btn()

        if self.bits_done:
            if self.guesses:
                self.guess_var.set(str(self.guesses[-1]))
            self.guess.config(state="disabled")
        self._refresh()
        if not self.save.flag("level1_tour_seen") and not self.bits_done:
            self.after(450, self.start_tour)

    # ------------------------------------------------------------ lab: hints
    def _hint_available(self):
        """The next hint is open once enough wrong attempts have been made."""
        return g.hint_unlocked(self.hints_shown, self.attempt)

    def next_hint(self):
        if self.hints_shown >= len(g.HINTS) or not self._hint_available():
            return
        self.hints_shown += 1
        self._hint_view = self.hints_shown - 1
        self.hint_text.config(text="%d.  %s" % (self.hints_shown, g.HINTS[self._hint_view]),
                              fg=C["text"])
        self._refresh_hint()

    def _refresh_hint(self):
        n = self.hints_shown
        if n >= len(g.HINTS):
            self.hint_btn.pack_forget()             # nothing left to reveal
        elif not self.hint_btn.winfo_ismapped():
            self.hint_btn.pack(fill="x", pady=(8, 0))
        if n >= len(g.HINTS):
            pass
        elif not self._hint_available():
            need = self.hints_shown - self.attempt
            self.hint_btn.config(text="HINT %d: AFTER %d MORE MISS%s"
                                      % (n + 1, need, "" if need == 1 else "ES"))
            self.hint_btn.set_enabled(False)
        else:
            self.hint_btn.config(text="SHOW HINT %d OF %d" % (n + 1, len(g.HINTS)))
            self.hint_btn.set_enabled(True)
        if n > 1:                                   # click the text to flip between hints
            self.hint_text.bind("<Button-1>", lambda e: self._cycle_hint())
            self.hint_text.config(cursor="hand2")

    def _cycle_hint(self):
        self._hint_view = (self._hint_view + 1) % self.hints_shown
        self.hint_text.config(text="%d.  %s\n(click to see your other hints)"
                                   % (self._hint_view + 1, g.HINTS[self._hint_view]))

    # ------------------------------------------------------- lab: the tour
    def _tour_steps(self):
        return [
            (None, "Welcome, attacker",
             "Your target is a smart lock with a secret 16-bit key. You can't see the "
             "key or the code, but you can time how long the lock takes to run.\n\n"
             "Your goal: work out how many of the 16 key bits are 1."),
            (self.t_brief, "How the lock works",
             "For every key bit the lock does a square. If the bit is 1, it also does "
             "a multiply. So the more 1 bits the key has, the longer each run takes."),
            (self.t_specs, "Your tools",
             "These are the numbers you'll need: how long one square and one multiply "
             "take. Keep them in mind."),
            (self.t_meas, "Step 1 · Measure",
             "Pick how many runs to time, then press Run batch. You can run up to "
             "%d batches. More runs give a more reliable answer." % g.MAX_BATCHES),
            (self.t_scope, "Read the results",
             "Each dot is one run. Random jitter makes the dots scatter, so one run "
             "isn't enough. The white line is the running mean: it settles down as you "
             "add runs. The yellow line in the histogram marks the mean. The KEY button "
             "in the corner hides or shows the batch colour key."),
            (self.t_stats, "The numbers",
             "The exact mean time is here. The standard error tells you how much the "
             "mean could still move. Smaller is better."),
            (self.t_sub, "Step 2 · Submit",
             "Enter how many key bits are 1. You get 3 attempts, worth 3, 2 and 1 "
             "points. You'll only be told correct or incorrect, and you can't submit "
             "the same wrong number twice."),
            (self.t_hint, "Need help?",
             "Hints are here and don't cost points. Hint 1 is open now; hint 2 unlocks "
             "after a wrong attempt and hint 3 after a second one. You can replay this "
             "tour from \"How to play\" at the top."),
        ]

    def start_tour(self):
        if not hasattr(self, "t_brief") or not self.t_brief.winfo_exists():
            return                                  # not in the lab view
        self.end_tour()
        self.save.set_flag("level1_tour_seen")
        steps = [s for s in self._tour_steps() if s[0] is None or s[0].winfo_ismapped()]
        self.tour = {"i": 0, "steps": steps, "card": None, "hl": None}
        self._tour_show()

    def end_tour(self):
        t = self.tour
        if not t:
            return
        self.tour = None
        if t["hl"] is not None:
            try:
                t["hl"].config(bg=C["border"])
            except tk.TclError:
                pass
        if t["card"] is not None:
            try:
                t["card"].destroy()
            except tk.TclError:
                pass

    def _tour_move(self, d):
        i = self.tour["i"] + d
        if i >= len(self.tour["steps"]):
            self.end_tour()
            return
        self.tour["i"] = max(0, i)
        self._tour_show()

    def _tour_show(self):
        t, F = self.tour, self.F
        if t["hl"] is not None:
            t["hl"].config(bg=C["border"])
        if t["card"] is not None:
            t["card"].destroy()
        target, title, text = t["steps"][t["i"]]
        n = len(t["steps"])
        if target is not None:
            target.config(bg=C["warn"])             # bright border = highlighted panel
        t["hl"] = target

        W = px(360)
        card = tk.Frame(self, bg=C["warn"])
        t["card"] = card
        inner = tk.Frame(card, bg=C["panel2"])
        inner.pack(fill="both", expand=True, padx=3, pady=3)
        pad = tk.Frame(inner, bg=C["panel2"])
        pad.pack(fill="both", expand=True, padx=16, pady=14)
        tk.Label(pad, text="HOW TO PLAY  ·  %d / %d" % (t["i"] + 1, n), bg=C["panel2"],
                 fg=C["warn"], font=F["label"]).pack(anchor="w")
        tk.Label(pad, text=title, bg=C["panel2"], fg=C["text"], font=F["h2"]).pack(
            anchor="w", pady=(4, 6))
        tk.Label(pad, text=text, bg=C["panel2"], fg=C["text"], font=F["small"],
                 wraplength=W - px(50), justify="left").pack(anchor="w")
        dots = Pips(pad, n, bg=C["panel2"], size=9, gap=4)
        dots.pack(anchor="w", pady=(12, 0))
        dots.set(t["i"] + 1, on="warn", off="dim")
        row = tk.Frame(pad, bg=C["panel2"])
        row.pack(fill="x", pady=(10, 0))
        last = t["i"] == n - 1
        RetroButton(row, "LET'S GO!" if last else "NEXT >", lambda: self._tour_move(1),
                    font=F["smallb"]).pack(side="right")
        if t["i"] > 0:
            RetroButton(row, "< BACK", lambda: self._tour_move(-1), kind="secondary",
                        font=F["small"]).pack(side="right", padx=6)
        if not last:
            skip = tk.Label(row, text="Skip tour", bg=C["panel2"], fg=C["muted"],
                            font=F["small"], cursor="hand2")
            skip.pack(side="left")
            skip.bind("<Button-1>", lambda e: self.end_tour())

        # place the card beside the highlighted panel
        self.update_idletasks()
        cw, ch = self.winfo_width(), self.winfo_height()
        card.place(x=0, y=0, width=W)
        card.update_idletasks()
        h = card.winfo_reqheight()
        if target is None:
            x, y = (cw - W) // 2, (ch - h) // 2
        else:
            tx = target.winfo_rootx() - self.winfo_rootx()
            ty = target.winfo_rooty() - self.winfo_rooty()
            tw, th = target.winfo_width(), target.winfo_height()
            if tx + tw / 2 < cw * 0.3:              # left column -> card on its right
                x, y = tx + tw + 16, ty
            elif tx + tw / 2 > cw * 0.7:            # right column -> card on its left
                x, y = tx - W - 16, ty
            elif th > ch * 0.4:                     # big centre panel -> inside it
                x, y = tx + tw - W - 20, ty + 20
            else:                                   # small centre element -> below it
                x, y = tx + (tw - W) // 2, ty + th + 16
            y = max(10, min(y, ch - h - 10))
        card.place(x=x, y=y, width=W)
        card.lift()

    # ------------------------------------------------------- lab: actions
    def run_batch(self):
        if self.n_batches >= g.MAX_BATCHES:
            return
        new = self.sim.run_batch(self.runs_var.get())
        self.n_batches += 1
        self.times = np.concatenate([self.times, new])
        self.batch_ids = np.concatenate([self.batch_ids, np.full(len(new), self.n_batches)])
        self._refresh()

    def clear_runs(self):
        self.times = np.empty(0)
        self.batch_ids = np.empty(0, dtype=int)
        self.n_batches = 0
        self._refresh()

    def toggle_key(self):
        self.show_key = not self.show_key
        self.save.set_flag("level1_hide_key", not self.show_key)
        self._refresh_key_btn()
        self._draw()

    def _refresh_key_btn(self):
        self.key_btn.config(text="HIDE KEY" if self.show_key else "SHOW KEY")

    def submit_bits(self):
        if self.bits_done or not self.submit_btn.enabled:
            return
        try:
            guess = int(self.guess_var.get().strip())
            if not 0 <= guess <= g.KEY_BITS:
                raise ValueError
        except ValueError:
            audio.play("wrong")
            self.feedback.config(text="Enter a whole number from 0 to %d." % g.KEY_BITS,
                                 fg=C["warn"])
            return
        if guess in self.guesses:                   # same wrong answer again: no attempt used
            audio.play("wrong")
            self.feedback.config(fg=C["warn"],
                                 text="Already tried %d - not counted. Pick another number."
                                      % guess)
            return
        self.attempt += 1
        self.guesses.append(guess)
        audio.play("correct" if guess == self.sim.ones else "wrong")
        if guess == self.sim.ones:
            self.bit_points = g.points_for_attempt(self.attempt)
            self.bits_done = True
            self.feedback.config(fg=C["good"], text="CORRECT!  +%d points" % self.bit_points)
        elif self.attempt >= g.MAX_ATTEMPTS:
            self.bits_done = True
            self.feedback.config(fg=C["bad"], text="INCORRECT. No attempts left.")
        else:
            msg = "INCORRECT. Try again."
            if self.attempt < len(g.HINTS) and g.hint_unlocked(self.attempt, self.attempt):
                msg += "  Hint %d unlocked." % (self.attempt + 1)
            self.feedback.config(fg=C["bad"], text=msg)
        self._persist(attempt=self.attempt, bits_done=self.bits_done,
                      bit_points=self.bit_points, guesses=list(self.guesses))
        if self.bits_done:
            self._finish_trace()
        self._refresh()

    def _finish_trace(self):
        """1A is over: record it, then offer the way on (1B) or a new try."""
        solved = self.bit_points > 0
        if not self.practice:
            if solved:
                self.save.mark_complete("level1a", attempt=self.attempt, bits_done=True,
                                        guesses=list(self.guesses), ones=self.sim.ones,
                                        seed=self.save.seed,
                                        score=self.bit_points, max_score=BIT_MAX)
            else:                                  # all 3 wrong: new seed, replay 1A
                self.new_seed = self.save.fail_level("level1a", 0, BIT_MAX)
        F = self.F
        if solved:
            body, close = self._modal("LEVEL 1A COMPLETE",
                                      "Trace challenge: %d / %d points"
                                      % (self.bit_points, BIT_MAX), width=560)
            text = ("Full marks!" if self.bit_points == BIT_MAX else
                    "Solved on attempt %d. You can retry Level 1A from the main menu for "
                    "full points (that scrambles the seed)." % self.attempt)
            if self.save.made_up("level1") and not self.practice:
                text += ("\n\nLevel 1 is now complete: with your Level 1B points the "
                         "level total is %s, enough to pass." % self.save.score_text("level1"))
            else:
                text += "\n\nNext: Level 1B - explain your reasoning in writing."
        else:
            body, close = self._modal("LEVEL 1A FAILED", "Trace challenge: 0 / %d points"
                                      % BIT_MAX, width=560)
            text = "All 3 attempts were wrong. The key had %d one-bits." % self.sim.ones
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
            RetroButton(row, "CONTINUE TO LEVEL 1B >", self.go_to_b,
                        font=F["btn"]).pack(side="right")
            RetroButton(row, "STAY HERE", close, kind="secondary",
                        font=F["btn"]).pack(side="right", padx=(0, 10))
        else:
            RetroButton(row, "TRY AGAIN", self.restart, font=F["btn"]).pack(side="right")
            RetroButton(row, "BACK TO MENU", lambda: self.app.show_menu(
                message=self.app.fail_message("level1a", self.new_seed), seconds=6),
                kind="secondary", font=F["btn"]).pack(side="right", padx=(0, 10))

    def _refresh(self):
        left = g.MAX_ATTEMPTS - self.attempt
        self.pips.set(left, on="cyan", off="dim")
        if self.bits_done:
            self.worth_lbl.config(text="")
        else:
            pts = g.points_for_attempt(self.attempt + 1)
            self.worth_lbl.config(
                text="Worth %d pts  ·  tried %s" % (pts, ", ".join(map(str, self.guesses)))
                if self.guesses else "Next correct answer: %d pts" % pts)
        if self.n_batches < g.MAX_BATCHES:
            self.run_btn.config(text="> RUN BATCH  %d/%d" % (self.n_batches + 1, g.MAX_BATCHES))
            self.run_btn.set_enabled(True)
        else:
            self.run_btn.config(text="BATCH LIMIT REACHED")
            self.run_btn.set_enabled(False)
        has_data = len(self.times) >= g.MIN_RUNS
        self.submit_btn.set_enabled(has_data and not self.bits_done)
        placeholder = "Run at least one batch first."
        if not has_data and not self.bits_done and not self.feedback.cget("text"):
            self.feedback.config(text=placeholder, fg=C["muted"])
        elif has_data and self.feedback.cget("text") == placeholder:
            self.feedback.config(text="")
        if self.bits_done:
            if not self.feedback.cget("text"):      # e.g. coming back to a saved game
                self.feedback.config(
                    fg=C["good"] if self.bit_points else C["bad"],
                    text=("CORRECT!  +%d points" % self.bit_points) if self.bit_points
                    else "INCORRECT. No attempts left.")
            self.guess.config(state="disabled")
            self.explain_btn.config(text="SEE EXPLANATION" if self._b_done()
                                    else "SEE THE ANSWER")
            if not self.explain_btn.winfo_ismapped():
                self.explain_btn.pack(fill="x", pady=(8, 0))
            self.hint_panel.outer.pack_forget()     # hints are only for the bit-count puzzle
            if self.review:
                self.next_btn.config(text="< BACK TO MENU")
                self.next_btn.command = self.app.show_menu
            elif self.bit_points:
                self.next_btn.config(text="CONTINUE: LEVEL 1B >")
                self.next_btn.command = self.go_to_b
            else:
                self.next_btn.config(text="TRY AGAIN (NEW SEED) >")
                self.next_btn.command = self.restart
            self.next_btn.pack(fill="x", pady=(12, 0))
        self.score_lbl.config(text=self._score_text())
        self._refresh_hint()

        t = self.times
        if len(t):
            sd = t.std(ddof=1) if len(t) > 1 else 0.0
            self.stat_lbls["n"].config(text="%d" % len(t))
            self.stat_lbls["mean"].config(text=format(t.mean(), ",.1f"))
            self.stat_lbls["std"].config(text=format(sd, ",.1f"))
            self.stat_lbls["sem"].config(text="± " + format(sd / np.sqrt(len(t)), ",.1f"))
        else:
            for v in self.stat_lbls.values():
                v.config(text="—")
        self._draw()

    def _draw(self):
        a1, a2 = self.ax_runs, self.ax_hist
        a1.clear()
        a2.clear()
        style_axes(a1, "EXECUTION TIME PER RUN", "run #", "time (µs)")
        style_axes(a2, "DISTRIBUTION OF TIMES", "time (µs)", "runs")
        t = self.times
        if not len(t):
            for ax in (a1, a2):
                ax.set_xticks([])
                ax.set_yticks([])
            a1.text(0.5, 0.5, "NO MEASUREMENTS YET - PRESS  > RUN BATCH",
                    transform=a1.transAxes, ha="center", va="center", color=C["dim"],
                    fontsize=10)
            self.canvas.draw_idle()
            return

        palette = [C["cyan"], C["amber"], C["good"], "#d2a8ff", "#ff9b6b",
                   "#7ee0e6", "#ff6fae", "#b8f35a", "#6f8cff", "#e8e8e8"]   # one per batch
        x = np.arange(1, len(t) + 1)
        for b in np.unique(self.batch_ids):
            m = self.batch_ids == b
            a1.scatter(x[m], t[m], s=22, marker="s", color=palette[(b - 1) % len(palette)],
                       linewidths=0, label="batch %d" % b)
        running = np.cumsum(t) / x
        a1.plot(x, running, color=C["text"], linewidth=2.5, label="running mean")
        a1.set_xlim(0, max(len(t) + 1, g.MIN_RUNS))
        pad = max(3 * g.JITTER_SIGMA_US, 1)
        a1.set_ylim(t.mean() - 1.6 * pad, t.mean() + 1.6 * pad)
        if self.show_key:
            leg = a1.legend(loc="upper right", fontsize=7, facecolor=C["panel2"],
                            edgecolor=C["border"], labelcolor=C["text"], ncol=4)
            leg.get_frame().set_alpha(0.95)

        bins = max(10, min(30, len(t) // 4))
        a2.hist(t, bins=bins, color=C["cyan"], edgecolor=C["inset"], linewidth=1)
        mean = t.mean()
        sem = t.std(ddof=1) / np.sqrt(len(t)) if len(t) > 1 else 0
        a2.axvspan(mean - sem, mean + sem, color=C["warn"], alpha=0.25, linewidth=0)
        a2.axvline(mean, color=C["warn"], linewidth=2.5)
        a2.text(mean, a2.get_ylim()[1] * 0.92, "  mean = %s µs" % format(mean, ",.1f"),
                color=C["warn"], fontsize=8, va="top")
        self.canvas.draw_idle()

    # ------------------------------------------------- lab: answer + explanation
    def _close_modal(self):
        if self._modal_close is not None:
            self._modal_close()

    def _modal(self, label, title, width=640):
        """Overlay with a centred card on top of the current view.
        Returns (body_frame, close_fn)."""
        self.end_tour()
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

    def show_model_answer(self):
        """Part B: the question that was answered and a model answer to it
        (nothing about the trace challenge's answer)."""
        q = question_pools.answered(self.save, "level1", self.question)
        body, close = self._modal("EXPLANATION", "A Model Answer")
        for text, color, fnt, pady in question_pools.model_answer_lines(q, C, self.F):
            tk.Label(body, text=text, bg=C["panel2"], fg=color, font=fnt, wraplength=px(590),
                     justify="left", anchor="w").pack(fill="x", pady=pady)
        RetroButton(body, "GOT IT", close, font=self.F["btn"]).pack(anchor="e", pady=(6, 0))

    def show_explanation(self):
        """Part A: the correct bit count and (once 1B is submitted) how to get
        it from the player's own data. Part B: the model answer."""
        if self.part == "b":
            self.show_model_answer()
            return
        if not self.bits_done:
            return
        F = self.F
        k = self.ones
        solved = self.bit_points > 0
        body, close = self._modal("THE ANSWER", "The key has %d one-bits" % k)
        W = px(590)

        def para(text, color=C["text"], fnt=None, pady=(0, 8)):
            tk.Label(body, text=text, bg=C["panel2"], fg=color, font=fnt or F["small"],
                     wraplength=W, justify="left", anchor="w").pack(fill="x", pady=pady)

        if self.guesses:
            para("Your answers: %s" % ", ".join(str(x) for x in self.guesses)
                 + ("" if solved else "   -   Correct answer: %d" % k),
                 C["good"] if solved else C["bad"], F["smallb"])

        if not self._b_done():
            # Before the written explanation is in, only the number is shown: the
            # reasoning would otherwise be copied straight into the short answer.
            para("How to work this out from your own measurements unlocks after you "
                 "submit your written explanation in Level 1B.", C["muted"], pady=(2, 12))
            RetroButton(body, "GOT IT", close, font=F["btn"]).pack(anchor="e")
            return

        squares = g.KEY_BITS * g.T_S_US
        para("YOUR KEY: T = 16 × %.0f + %d × %.0f = %s µs  (without jitter)"
             % (g.T_S_US, k, g.T_M_US, format(squares + k * g.T_M_US, ",.0f")),
             C["warn"], F["smallb"], pady=(4, 8))

        if len(self.times):
            m = self.times.mean()
            est = (m - squares) / g.T_M_US
            para("Working it out from YOUR measurements:", C["muted"], F["smallb"],
                 pady=(2, 2))
            para("1. Mean of your %d runs          = %s µs\n"
                 "2. Subtract 16 squares (16 × %.0f) = %s µs\n"
                 "3. Divide by one multiply (%.0f)   = %.2f\n"
                 "4. Round to a whole number         = %d"
                 % (len(self.times), format(m, ",.1f"), g.T_S_US,
                    format(m - squares, ",.1f"), g.T_M_US, est, round(est)))
            if round(est) != k:
                para("Your mean was still too noisy to land on the right number. "
                     "More runs would have pulled the mean closer to the true value.",
                     C["muted"])
        RetroButton(body, "GOT IT", close, font=F["btn"]).pack(anchor="e")

    # ------------------------------------------------------ restart / back
    def _restart_needs_new_seed(self):
        if self.new_seed:                          # failing already gave a new seed
            return False
        return not self.practice and (self.attempt > 0 or self.bits_done)

    def confirm_restart(self):
        new_seed = self._restart_needs_new_seed()
        body, close = self._modal("RESTART", "Restart Level 1A?", width=520)
        text = ("Your measurements and hints will be cleared.")
        if new_seed:
            text += (" Because you have already submitted an answer, you will get a NEW "
                     "seed: the lock gets a different key, and your attempts start again "
                     "from 3.")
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
            self.save.data["levels"].pop("level1a", None)
            self.save.save()
        self.app.open_level("level1a")             # builds a fresh screen
        if seed:
            self.app.screen.feedback.config(
                fg=C["warn"], text="Level restarted with a new seed (%s)." % seed)

    # =========================================================================
    # View 2: short answer
    # =========================================================================
    def show_short_answer(self):
        self._clear()
        F = self.F
        rec_b = self.save.data["levels"].get("level1b", {})
        if self.review:                            # the question that was answered
            self.q_index = int(rec_b.get("question", 0))
            self.question = question_pools.POOLS["level1"][self.q_index]
        elif self.question is None:                # random pick, never the last one again
            self.q_index, self.question = question_pools.pick(self.save, "level1")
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
                q, self, "level1", F, bg=C["panel"])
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
        self.sa_points = sum(pts[rid] for rid, met, _, _ in results if met)
        question_pools.release(self.save, "level1")   # next time: a different question
        self.score_lbl.config(text=self._score_text())
        self.passed = progress.passed(self.sa_points, SA_MAX)
        if not self.review:
            audio.play("correct" if self.passed else "wrong")
        if not self.practice:                        # 1B is now scored
            if self.passed:
                self.save.mark_complete("level1b", score=self.sa_points, max_score=SA_MAX,
                                        answer=text, question=self.q_index)
            else:                                    # failed: a new question next time
                self.save.fail_level("level1b", self.sa_points, SA_MAX)
                self.save.update_level("level1b", question=self.q_index)

        self.answer.config(height=4)           # make room for the result and buttons
        tk.Label(self.sa_result, text="Explanation: %d / %d points"
                 % (self.sa_points, SA_MAX),
                 bg=C["panel"], fg=C["text"], font=F["h2"]).pack(anchor="w", pady=(0, 6))
        for rid, met, desc, hint in results:
            row = tk.Frame(self.sa_result, bg=C["panel"])
            row.pack(fill="x", pady=2)
            tk.Label(row, text="[+%d]" % (pts[rid] if met else 0),
                     bg=C["panel"], fg=C["good"] if met else C["bad"],
                     font=F["bodyb"]).pack(side="left", padx=(0, 8))
            tk.Label(row, text=desc if met else "Missing - hint: %s" % hint, bg=C["panel"],
                     fg=C["text"] if met else C["muted"], font=F["body"], anchor="w",
                     justify="left", wraplength=px(960)).pack(side="left", fill="x")
        if self.sa_points < SA_MAX and not self.review:   # not full marks: retry here
            top = tk.Frame(self.sa_result, bg=C["panel"])
            top.pack(fill="x", pady=(10, 0))
            RetroButton(top, "TRY AGAIN", self.confirm_try_again, kind="blue",
                        font=F["btn"]).pack(side="right")
        row = tk.Frame(self.sa_result, bg=C["panel"])
        row.pack(fill="x", pady=(10, 0))
        RetroButton(row, "FINISH LEVEL >", self.show_results,
                    font=F["btn"]).pack(side="right")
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
            self.save.retry("level1b")
        self.app.open_level("level1b")

    def show_results(self):
        self._clear()
        F = self.F
        passed = getattr(self, "passed", True)
        a_res = self.save.result("level1a")
        a_pts = a_res[0] if a_res else 0
        total = a_pts + self.sa_points
        self._title("Level 1B complete" if passed else "Level 1B failed")
        self.help_btn.grid_remove()
        self.restart_btn.grid_remove()
        wrap = tk.Frame(self.stage, bg=C["bg"])
        wrap.pack(fill="both", expand=True, padx=24, pady=(0, 20))

        top = tk.Frame(wrap, bg=C["bg"])
        top.pack(fill="x")
        need = int(-(-progress.PASS_FRACTION * SA_MAX // 1))         # 5 of 7
        cards = [("1A Trace challenge", "%d / %d" % (a_pts, BIT_MAX),
                  "solved on attempt %d" % self.attempt if a_pts and self.attempt
                  else ("solved" if a_pts else "not solved yet")),
                 ("1B Short response", "%d / %d" % (self.sa_points, SA_MAX),
                  "PASSED" if passed else "FAILED - %d needed to pass" % need),
                 ("Level 1 total", "%d / %d" % (total, progress.MAX_SCORES["level1"]),
                  "LEVEL COMPLETE" if self.save.is_complete("level1") else "")]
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
            sub_fg = C["muted"] if i != 1 else (C["good"] if passed else C["bad"])
            tk.Label(inner, text=sub, bg=C["panel"], fg=sub_fg,
                     font=F["small"]).pack(anchor="w", padx=16, pady=(0, 12))

        made_up = not passed and not self.practice and self.save.made_up("level1")
        if made_up:
            ok = panel(wrap, "Level 1 passed", F, fill="x", pady=(16, 0), accent="good")
            tk.Label(ok, text="Level 1B is below %d of %d on its own, but your Level 1A "
                     "points make up the difference: the level total of %s is enough to "
                     "pass. You can still try Level 1B again for more points."
                     % (need, SA_MAX, self.save.score_text("level1")), bg=C["panel"],
                     fg=C["text"], font=F["body"], justify="left",
                     wraplength=px(1060)).pack(anchor="w")
        elif not passed:
            fail = panel(wrap, "Level 1B failed", F, fill="x", pady=(16, 0), accent="bad")
            note = ("You need at least %d of %d points to pass - or a level total of at "
                    "least 7 of 10, so more points in Level 1A also help. Press TRY AGAIN "
                    "for a different question." % (need, SA_MAX))
            if self.practice:
                note += " (Practice run: your record was not changed.)"
            tk.Label(fail, text=note, bg=C["panel"], fg=C["text"], font=F["body"],
                     justify="left", wraplength=px(1060)).pack(anchor="w")

        k = self.ones
        reveal = panel(wrap, "What you learned about the key", F, fill="x", pady=(16, 0))
        tk.Label(reveal, bg=C["panel"], fg=C["text"], font=F["body"], justify="left",
                 wraplength=px(1060), text=(
                     "The key has %d one-bits, so every run did 16 squares and %d "
                     "multiplies:   T ≈ 16 × %.0f + %d × %.0f = %s µs.   Averaging many "
                     "runs cancels the jitter, so the mean pins down the number of "
                     "multiplies." % (k, k, g.T_S_US, k, g.T_M_US,
                                      format(16 * g.T_S_US + k * g.T_M_US, ",.0f")))).pack(
            anchor="w")
        boxes = tk.Frame(reveal, bg=C["panel"])
        boxes.pack(anchor="w", pady=(14, 6))
        for _ in range(g.KEY_BITS):
            tk.Label(boxes, text="?", width=3, bg=C["inset"], fg=C["warn"], font=F["stat"],
                     highlightthickness=2, highlightbackground=C["border"]).pack(
                side="left", padx=2, ipady=5)
        tk.Label(reveal, bg=C["panel"], fg=C["muted"], font=F["body"],
                 text="%d of these 16 bits are 1 - but timing can't tell you which ones. "
                      "A power trace can.  ->  Level 2: Simple Power Analysis" % k).pack(
            anchor="w", pady=(4, 0))

        if self.sa_points < SA_MAX and not self.review:   # not full marks: retry here
            again = tk.Frame(wrap, bg=C["bg"])
            again.pack(fill="x", pady=(16, 0))
            RetroButton(again, "TRY AGAIN", self.confirm_try_again, kind="blue",
                        font=F["btn"]).pack(side="right")
        btns = tk.Frame(wrap, bg=C["bg"])
        btns.pack(fill="x", pady=(10 if self.sa_points < SA_MAX and not self.review
                                    else 16, 0))
        if self.practice:
            back = lambda: self.app.show_menu()
        elif passed or made_up:
            back = lambda: self.app.show_menu(
                message="LEVEL 2 UNLOCKED!" if self.save.is_complete("level1")
                else "LEVEL 1B PASSED!")
        else:
            back = lambda: self.app.show_menu(
                message=self.app.fail_message("level1b"), seconds=6)
        RetroButton(btns, "BACK TO MENU", back, font=F["btn"]).pack(side="right")
        RetroButton(btns, "SEE FULL EXPLANATION", self.show_explanation, kind="secondary",
                    font=F["btn"]).pack(side="right", padx=(0, 10))

    def destroy(self):
        self.end_tour()
        super().destroy()
