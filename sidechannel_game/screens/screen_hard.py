"""
screen_hard.py -- HARD MODE: the timing challenge and the two trace challenges
against the clock.

Hard mode is unlocked by finishing the game with a perfect score (see the
congratulations screen). It only has the timing / trace challenges of Levels 1-3, and
compared with normal play:

  * a clock per level (progress.HARD_SECONDS: Level 1 10 s, Level 2 45 s,
    Level 3 1 min): TIME LEFT ticks every second; at 0 the level fails and the player goes back to the hard-mode menu
  * one submission: a wrong answer fails the level
  * no mission briefing, no device specs, no objective text, no hints: the
    device specs S and M are seeded (progress.hard_specs) and shown only on
    the main menu, so players note them down before starting
  * 20% more noise (progress.HARD_NOISE)
  * crimson colours (retro.HARD_PALETTE)

Level 1  no statistics (runs, mean, std dev, std err), 5 batches of 20 runs
Level 2  no zoom: the whole trace only
Level 3  no zoom, batches of 10 traces up to 60, the single trace is always
         shown and the average can't be cleared

A failed level (wrong answer, time up, or leaving early) reseeds hard mode:
new S, new M, new keys. Clearing all three earns the trophy (progress.py).
"""

import math
import time
import tkinter as tk

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import audio
import config as cfg
import timing_rules as g
import progress
import retro
import sim
from retro import C, RetroButton, font, panel, px, style_axes, topbar

COL_W_BASE = 290
L1_BATCHES, L1_RUNS = 5, 20          # Level 1: 5 batches of 20 runs
L3_BATCH, L3_MAX = 10, 60            # Level 3: batches of 10, at most 60 traces
TITLES = {"level1": "Count the 1 Bits in the Secret Key",
          "level2": "Read the Key From the One Power Trace",
          "level3": "Average the Noise Away"}


def fmt_clock(secs):
    return "%d:%02d" % divmod(max(0, int(secs)), 60)


class HardLevel(tk.Frame):
    LEVEL_ID = None

    def __init__(self, master, app):
        retro.set_theme(True)                   # crimson until this screen closes
        super().__init__(master, bg=C["bg"])
        self.app, self.save, self.F = app, app.save, app.fonts
        self.seed = self.save.hard_seed
        self.t_s, self.ratio = self.save.hard_specs
        self.t_m = self.t_s * self.ratio
        self.done = False                       # answered, timed out or left
        self._modal_close = None
        self._timer_job = None
        self._shown = None
        self.total_secs = progress.HARD_SECONDS[self.LEVEL_ID]
        F = self.F

        n = self.LEVEL_ID[-1]
        self.bar, right = topbar(self, F, "HARD MODE  -  LEVEL %sA  -  %s" % (
                                     n, "TIMING CHALLENGE" if n == "1" else "TRACE CHALLENGE"),
                                 TITLES[self.LEVEL_ID], self.confirm_leave)
        tk.Label(right, text="1 ATTEMPT  ·  NO HINTS", bg=C["bg"], fg=C["text"],
                 font=F["bodyb"]).pack(anchor="e")
        tk.Label(right, text="CLEARED BEFORE" if self.save.hard_cleared(self.LEVEL_ID)
                 else "THE CLOCK IS RUNNING", bg=C["bg"], fg=C["cyan"],
                 font=F["label"]).pack(anchor="e")

        self.stage = tk.Frame(self, bg=C["bg"])
        self.stage.pack(fill="both", expand=True)
        body = tk.Frame(self.stage, bg=C["bg"])
        body.pack(fill="both", expand=True, padx=24, pady=(0, 16))
        self.COL_W = px(COL_W_BASE)
        right_col = tk.Frame(body, bg=C["bg"], width=self.COL_W)
        right_col.pack(side="right", fill="y")
        right_col.pack_propagate(False)
        mid = tk.Frame(body, bg=C["bg"])
        mid.pack(side="left", fill="both", expand=True, padx=(0, 14))
        self.build(right_col, mid)
        self._build_timer(right_col)

        self.deadline = time.monotonic() + self.total_secs
        self._tick()

    # ----------------------------------------------------------------- helpers
    def _label(self, parent, text, fg=None, fnt=None, **pack):
        lbl = tk.Label(parent, text=text, bg=C["panel"], fg=fg or C["text"],
                       font=fnt or self.F["small"], wraplength=self.COL_W - px(50),
                       justify="left", anchor="w")
        lbl.pack(fill="x", **pack)
        return lbl

    def _scope(self, mid, rows=1):
        outer = tk.Frame(mid, bg=C["border"])
        outer.pack(fill="both", expand=True)
        scope = tk.Frame(outer, bg=C["inset"])
        scope.pack(fill="both", expand=True, padx=3, pady=3)
        self.fig = Figure(figsize=(7, 5), dpi=100 * retro.UI["scale"], facecolor=C["inset"])
        axes = [self.fig.add_subplot(rows, 1, i + 1) for i in range(rows)]
        self.fig.subplots_adjust(left=0.11, right=0.97, top=0.93, bottom=0.1,
                                 hspace=0.5 if rows > 1 else 0.2)
        self.canvas = FigureCanvasTkAgg(self.fig, master=scope)
        self.canvas.get_tk_widget().configure(bg=C["inset"], highlightthickness=0)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=4, pady=4)
        return axes

    def _submit_row(self, parent, text, command):
        self.submit_btn = RetroButton(parent, text, command, kind="blue", sound=None,
                                      font=self.F["btn"])
        self.submit_btn.pack(fill="x")
        self.feedback = self._label(parent, "One attempt. A wrong answer fails the level.",
                                    fg=C["muted"], pady=(6, 0))

    # ------------------------------------------------------------------- clock
    def _build_timer(self, right):
        box = panel(right, "Time left", self.F, fill="x", pady=(8, 0))
        self.clock_lbl = tk.Label(box, text=fmt_clock(self.total_secs), bg=C["panel"],
                                  fg=C["text"], font=font(30, True))
        self.clock_lbl.pack(anchor="w")
        self.clock_bar = tk.Canvas(box, height=px(10), bg=C["inset"], highlightthickness=0,
                                   bd=0)
        self.clock_bar.pack(fill="x", pady=(4, 2))
        self.clock_bar.bind("<Configure>", lambda e: self._shown is not None
                            and self._show_time(self._shown))

    def _show_time(self, secs):
        low = secs <= (10 if self.total_secs >= 30 else 3)
        self.clock_lbl.config(text=fmt_clock(secs),
                              fg=C["bad"] if low and secs % 2 == 0 else C["text"])
        self.clock_bar.delete("all")
        w = max(1, self.clock_bar.winfo_width())
        share = secs / float(self.total_secs)
        self.clock_bar.create_rectangle(0, 0, int(w * share), px(10), outline="",
                                        fill=C["bad"] if low else C["cyan"])

    def _tick(self):
        """Update the clock once per second, exactly on the second, with one
        tick sound each time it changes."""
        self._timer_job = None
        if self.done:
            return
        left = self.deadline - time.monotonic()
        secs = max(0, int(math.ceil(left - 1e-6)))
        if secs != self._shown:
            self._shown = secs
            self._show_time(secs)
            if secs > 0:
                audio.play("tick")
        if left <= 0:
            self.time_up()
            return
        frac = left - math.floor(left)                 # until the next whole second
        self._timer_job = self.after(max(15, int(frac * 1000) + 5 if frac > 0.001 else 1000),
                                     self._tick)

    def _stop_clock(self):
        self.done = True
        if self._timer_job is not None:
            try:
                self.after_cancel(self._timer_job)
            except tk.TclError:
                pass
            self._timer_job = None
        audio.stop("tick")

    @property
    def secs_left(self):
        return max(0, int(math.ceil(self.deadline - time.monotonic())))

    # ---------------------------------------------------------------- outcomes
    def time_up(self):
        self._stop_clock()
        self._close_modal()
        self.save.hard_fail(self.LEVEL_ID)
        if getattr(self, "submit_btn", None) is not None:
            self.submit_btn.set_enabled(False)
        body, close = self._modal("HARD LEVEL %sA FAILED" % self.LEVEL_ID[-1], "Time's up!")
        tk.Label(body, text="The clock ran out. The device has been reseeded: S, M and the "
                 "key are new. Check the main menu for the new specs.", bg=C["panel2"],
                 fg=C["text"], font=self.F["small"], wraplength=px(500),
                 justify="left").pack(anchor="w", pady=(0, 14))
        RetroButton(body, "BACK TO MENU", self.app.show_menu,
                    font=self.F["btn"]).pack(anchor="e")

    def finish(self, right, answer_text):
        """Called once the single answer is in."""
        secs = self.secs_left
        self._stop_clock()
        self.submit_btn.set_enabled(False)
        F = self.F
        trophy = False
        if right:
            audio.play("correct")
            trophy = self.save.hard_clear(self.LEVEL_ID, time_left=secs)
            body, close = self._modal("HARD LEVEL %sA CLEARED" % self.LEVEL_ID[-1],
                                      "Correct, with %s to spare!" % fmt_clock(secs))
            text = "One attempt, no hints, against the clock: well done."
            if trophy:
                self.save.set_flag("trophy_pending")      # the menu shows TrophyScreen
                text += "\n\nThat was the last one: every hard level is cleared!"
            else:
                left = [l for l in progress.HARD_LEVELS if not self.save.hard_cleared(l)]
                if left:
                    text += "\n\nStill to clear in hard mode: %s." % ", ".join(
                        progress.level_name(l) for l in left)
        else:
            audio.play("wrong")
            self.save.hard_fail(self.LEVEL_ID)
            body, close = self._modal("HARD LEVEL %sA FAILED" % self.LEVEL_ID[-1],
                                      "Incorrect")
            text = ("The answer was %s.\n\nHard mode allows one attempt. The device has "
                    "been reseeded: S, M and the key are new. Check the main menu for the "
                    "new specs." % answer_text)
        tk.Label(body, text=text, bg=C["panel2"], fg=C["text"], font=F["small"],
                 wraplength=px(500), justify="left").pack(anchor="w", pady=(0, 14))
        RetroButton(body, "CONTINUE >" if right and trophy else "BACK TO MENU",
                    self.app.show_menu, font=F["btn"]).pack(anchor="e")

    def confirm_leave(self):
        if self.done:
            self.app.show_menu()
            return
        body, close = self._modal("LEAVE", "Leave this hard level?", width=520)
        tk.Label(body, text="The clock is still running. Leaving now counts as a failed "
                 "attempt, and the device specs are reseeded.", bg=C["panel2"],
                 fg=C["text"], font=self.F["small"], wraplength=px(460),
                 justify="left").pack(anchor="w", pady=(0, 14))
        row = tk.Frame(body, bg=C["panel2"])
        row.pack(fill="x")
        RetroButton(row, "LEAVE", self.leave, kind="bad",
                    font=self.F["btn"]).pack(side="right")
        RetroButton(row, "STAY", close, kind="secondary",
                    font=self.F["btn"]).pack(side="right", padx=(0, 10))

    def leave(self):
        if self.done:
            self.app.show_menu()
            return
        self._stop_clock()
        self.save.hard_fail(self.LEVEL_ID)
        self.app.show_menu()

    # ------------------------------------------------------------------ modals
    def _close_modal(self):
        if self._modal_close is not None:
            self._modal_close()

    def _modal(self, label, title, width=600):
        self._close_modal()
        shade = tk.Frame(self.stage, bg=C["inset"])
        shade.place(x=0, y=0, relwidth=1, relheight=1)
        box = tk.Frame(shade, bg=C["border_hi"])
        box.place(relx=0.5, rely=0.5, anchor="center", width=px(width))
        inner = tk.Frame(box, bg=C["panel2"])
        inner.pack(fill="both", expand=True, padx=3, pady=3)
        body = tk.Frame(inner, bg=C["panel2"])
        body.pack(fill="both", expand=True, padx=24, pady=18)
        tk.Label(body, text=label, bg=C["panel2"], fg=C["cyan"],
                 font=self.F["label"]).pack(anchor="w")
        tk.Label(body, text=title, bg=C["panel2"], fg=C["text"],
                 font=self.F["h1"]).pack(anchor="w", pady=(2, 10))

        def close():
            self._modal_close = None
            try:
                shade.destroy()
            except tk.TclError:
                pass
        self._modal_close = close
        return body, close

    def destroy(self):
        self._stop_clock()
        retro.set_theme(False)
        super().destroy()


# =============================================================================
# Level 1: timing
# =============================================================================
class HardLevel1(HardLevel):
    LEVEL_ID = "level1"

    def build(self, right, mid):
        self.sim = g.TimingSimulator(
            student_id="%s|hard1" % self.seed, t_s_us=self.t_s, t_m_us=self.t_m,
            jitter_us=cfg.L1_JITTER_SIGMA_IN_TM * self.t_m * progress.HARD_NOISE)
        self.times = np.empty(0)
        self.n_batches = 0
        F = self.F
        meas = panel(right, "1 · Measure", F, fill="x")
        self._label(meas, "Batches of %d runs, %d batches at most." % (L1_RUNS, L1_BATCHES))
        self.run_btn = RetroButton(meas, "", self.run_batch, font=F["btn"])
        self.run_btn.pack(fill="x", pady=(8, 0))

        sub = panel(right, "2 · Submit", F, fill="x", pady=(8, 0))
        self._label(sub, "Number of 1 bits in the key")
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
        self.guess.bind("<Return>", lambda e: self.submit())
        self._submit_row(sub, "SUBMIT ANSWER", self.submit)

        self.ax_runs, self.ax_hist = self._scope(mid, rows=2)
        # A fixed view (it must not centre on the mean, which would give it away)
        lo = g.KEY_BITS * self.t_s + (cfg.MIN_ONES - 1) * self.t_m
        hi = g.KEY_BITS * self.t_s + (cfg.MAX_ONES + 1) * self.t_m
        j = self.sim.jitter_us
        self.view = (lo - 2 * j, hi + 2 * j)
        self._refresh()

    def run_batch(self):
        if self.done or self.n_batches >= L1_BATCHES:
            return
        self.times = np.concatenate([self.times, self.sim.run_batch(L1_RUNS)])
        self.n_batches += 1
        self._refresh()

    def _refresh(self):
        if self.n_batches < L1_BATCHES:
            self.run_btn.config(text="> RUN BATCH  %d/%d" % (self.n_batches + 1, L1_BATCHES))
            self.run_btn.set_enabled(not self.done)
        else:
            self.run_btn.config(text="BATCH LIMIT REACHED")
            self.run_btn.set_enabled(False)
        self.submit_btn.set_enabled(len(self.times) > 0 and not self.done)
        a1, a2 = self.ax_runs, self.ax_hist
        a1.clear()
        a2.clear()
        style_axes(a1, "EXECUTION TIME PER RUN", "run", "time (µs)")
        style_axes(a2, "DISTRIBUTION OF TIMES", "time (µs)", "runs")
        t = self.times
        if not len(t):
            for ax in (a1, a2):
                ax.set_xticks([])
                ax.set_yticks([])
            a1.text(0.5, 0.5, "NO MEASUREMENTS YET - PRESS  > RUN BATCH",
                    transform=a1.transAxes, ha="center", va="center", color=C["dim"],
                    fontsize=10)
        else:
            x = np.arange(1, len(t) + 1)
            a1.scatter(x, t, s=22, marker="s", color=C["cyan"], linewidths=0)
            a1.set_xlim(0, L1_BATCHES * L1_RUNS + 1)
            a1.set_ylim(*self.view)
            a2.hist(t, bins=np.linspace(self.view[0], self.view[1], 41), color=C["cyan"],
                    edgecolor=C["inset"], linewidth=1)
            a2.set_xlim(*self.view)
        self.canvas.draw_idle()

    def submit(self):
        if self.done or not self.submit_btn.enabled:
            return
        try:
            guess = int(self.guess_var.get().strip())
            if not 0 <= guess <= g.KEY_BITS:
                raise ValueError
        except ValueError:
            audio.play("wrong")
            self.feedback.config(text="Enter a whole number from 0 to %d (no attempt used)."
                                 % g.KEY_BITS, fg=C["warn"])
            return
        self.guess.config(state="disabled")
        self.run_btn.set_enabled(False)
        self.finish(guess == self.sim.ones, "%d one-bits" % self.sim.ones)


# =============================================================================
# Levels 2 and 3: power traces
# =============================================================================
class HardPower(HardLevel):
    NOISY = False

    def build(self, right, mid):
        n_m = int(cfg.SAMPLES_PER_S * self.ratio + 0.5)        # samples in one multiply
        self.target = sim.Target(sim.seed_from_student_id(
            "%s|hard%s" % (self.seed, self.LEVEL_ID[-1])), samples_per_m=n_m)
        self.key = "".join(str(b) for b in self.target.key_bits)
        self.sample_us = self.t_s / float(cfg.SAMPLES_PER_S)
        self.bits = [0] * cfg.KEY_BITS
        F = self.F
        step = 1
        if self.NOISY:
            self.sum, self.count, self.last = None, 0, None
            acq = panel(right, "1 · Acquire traces", F, fill="x")
            self.used_lbl = self._label(acq, "", fg=C["amber"], fnt=F["smallb"])
            self.acq_btn = RetroButton(acq, "> ACQUIRE %d TRACES" % L3_BATCH, self.acquire,
                                       font=F["btn"])
            self.acq_btn.pack(fill="x", pady=(6, 0))
            step = 2
        else:
            self.trace = self.target.acquire_trace(cfg.L2_NOISE_SIGMA * progress.HARD_NOISE)

        sub = panel(right, "%d · Submit the key" % step, F, fill="x",
                    pady=(8, 0) if self.NOISY else 0)
        self._label(sub, "Bit 15 first; click a box to flip it.")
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
        self._submit_row(sub, "SUBMIT KEY", self.submit)
        (self.ax,) = self._scope(mid)
        self._refresh()

    def flip_bit(self, i):
        if self.done:
            return
        audio.play("click")
        self.bits[i] ^= 1
        self._refresh_bits()

    def _refresh_bits(self):
        for b, cell in zip(self.bits, self.bit_cells):
            cell.config(text=str(b), fg=C["amber_hi"] if b else C["dim"],
                        highlightbackground=C["amber"] if b else C["border"])

    def acquire(self):
        if self.done or self.count >= L3_MAX:
            audio.play("wrong")
            return
        for _ in range(min(L3_BATCH, L3_MAX - self.count)):
            tr = self.target.acquire_trace(cfg.L3_NOISE_SIGMA * progress.HARD_NOISE)
            self.sum = tr.copy() if self.sum is None else self.sum + tr
            self.count += 1
            self.last = tr
        self._refresh()

    def _refresh(self):
        self._refresh_bits()
        if self.NOISY:
            self.used_lbl.config(text="TRACES  ·  %d / %d USED" % (self.count, L3_MAX))
            self.acq_btn.set_enabled(self.count < L3_MAX and not self.done)
            if self.count >= L3_MAX:
                self.acq_btn.config(text="TRACE LIMIT REACHED")
            self.submit_btn.set_enabled(self.count > 0 and not self.done)
        ax = self.ax
        ax.clear()
        n = self.target.trace_length
        x = np.arange(n) * self.sample_us
        if self.NOISY:
            style_axes(ax, "AVERAGE OF %d TRACE%s"
                       % (self.count, "" if self.count == 1 else "S"),
                       "time (µs)", "supply current")
            if not self.count:
                ax.set_xticks([])
                ax.set_yticks([])
                ax.text(0.5, 0.5, "NO TRACES YET - PRESS  > ACQUIRE", transform=ax.transAxes,
                        ha="center", va="center", color=C["dim"], fontsize=10)
                self.canvas.draw_idle()
                return
            avg = self.sum / self.count
            ax.plot(x, self.last, color=C["muted"], linewidth=0.6, alpha=0.35)
            ax.plot(x, avg, color=C["cyan"], linewidth=1.8, drawstyle="steps-mid")
            lo, hi = np.percentile(avg, [1, 99])
        else:
            style_axes(ax, "ONE POWER TRACE", "time (µs)", "supply current")
            ax.plot(x, self.trace, color=C["cyan"], linewidth=1.3, drawstyle="steps-mid")
            lo, hi = self.trace.min(), self.trace.max()
        pad = max(4.0, 0.15 * (hi - lo))
        ax.set_ylim(min(lo, 0) - pad, hi + pad)
        ax.set_xlim(0, x[-1])
        self.canvas.draw_idle()

    def submit(self):
        if self.done or not self.submit_btn.enabled:
            return
        guess = "".join(map(str, self.bits))
        if self.NOISY:
            self.acq_btn.set_enabled(False)
        self.finish(guess == self.key, "the key " + " ".join(
            self.key[i:i + 4] for i in range(0, len(self.key), 4)))


class HardLevel2(HardPower):
    LEVEL_ID = "level2"


class HardLevel3(HardPower):
    LEVEL_ID = "level3"
    NOISY = True


SCREENS = {"level1": HardLevel1, "level2": HardLevel2, "level3": HardLevel3}
