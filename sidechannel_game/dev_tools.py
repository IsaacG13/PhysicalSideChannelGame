"""
dev_tools.py -- DEVELOPER MODE only: a panel on the main menu for setting the
score of every level part by hand, and for jumping to the congratulations
screen (screen_congrats.py) to check it.

Opened with the DEV TOOLS button that appears next to DEV MODE: ON. The scores
are written to the save as real results (as if played), so turn developer mode
off afterwards to see the game exactly as a student would.

  * a score that passes the part marks it complete (trace challenge: any
    points; everything else: 70%)
  * a lower score above 0 records a failed attempt
  * 0 erases the part's record

Hard mode: UNLOCK HARD switches it on, CLEAR HARD marks all three hard
levels cleared (the trophy), RESET HARD erases hard mode and the trophy,
TROPHY SCREEN clears hard mode and shows the screen that hands over the trophy.
"""

import tkinter as tk

import game_with_hints as g
import progress
import question_pools
import sim
from progress import MAX_SCORES, fmt_points, level_name
from retro import C, RetroButton, px

WALL = "#000000"
PARTS = ["intro", "level1a", "level1b", "level2a", "level2b", "level3a", "level3b", "review"]
STEP = {"intro": 2.5}                 # spin-box step (Introduction questions are 2.5)


class DevTools(tk.Frame):
    def __init__(self, master, app, on_close):
        super().__init__(master, bg=WALL)
        self.app, self.save, self.F = app, app.save, app.fonts
        self.on_close = on_close

        box = tk.Frame(self, bg=C["bad"])
        box.place(relx=0.5, rely=0.5, anchor="center")
        inner = tk.Frame(box, bg=C["panel2"])
        inner.pack(fill="both", expand=True, padx=3, pady=3)
        body = tk.Frame(inner, bg=C["panel2"])
        body.pack(fill="both", expand=True, padx=px(24), pady=px(16))

        tk.Label(body, text="DEVELOPER TOOLS", bg=C["panel2"], fg=C["bad"],
                 font=self.F["label"]).pack(anchor="w")
        tk.Label(body, text="Set scores", bg=C["panel2"], fg=C["text"],
                 font=self.F["h2"]).pack(anchor="w", pady=(2, 10))

        grid = tk.Frame(body, bg=C["panel2"])
        grid.pack(fill="x")
        self.vars = {}
        for row, pid in enumerate(PARTS):
            tk.Label(grid, text=level_name(pid), bg=C["panel2"], fg=C["text"],
                     font=self.F["small"], anchor="w").grid(row=row, column=0, sticky="w",
                                                           padx=(0, px(16)), pady=2)
            res = self.save.result(pid, real=True)
            var = tk.StringVar(value=fmt_points(res[0] if res else 0))
            var.trace_add("write", lambda *_: self._update_total())
            tk.Spinbox(grid, from_=0, to=MAX_SCORES[pid], increment=STEP.get(pid, 1),
                       textvariable=var, width=5, font=self.F["smallb"], justify="right",
                       format="%.1f" if pid in STEP else "%.0f",
                       bg=C["inset"], fg=C["amber_hi"], buttonbackground=C["panel"],
                       relief="flat", insertbackground=C["amber"]).grid(row=row, column=1)
            tk.Label(grid, text="/ %s" % fmt_points(MAX_SCORES[pid]), bg=C["panel2"],
                     fg=C["muted"], font=self.F["small"]).grid(row=row, column=2, sticky="w",
                                                              padx=(6, 0))
            self.vars[pid] = var
        self.total_lbl = tk.Label(body, text="", bg=C["panel2"], fg=C["amber"],
                                  font=self.F["label"])
        self.total_lbl.pack(anchor="w", pady=(8, 0))
        self._update_total()

        row = tk.Frame(body, bg=C["panel2"])
        row.pack(fill="x", pady=(10, 0))
        RetroButton(row, "ALL MAX", lambda: self._fill(True), kind="secondary",
                    font=self.F["small"]).pack(side="left")
        RetroButton(row, "ALL ZERO", lambda: self._fill(False), kind="secondary",
                    font=self.F["small"]).pack(side="left", padx=(6, 0))
        row3 = tk.Frame(body, bg=C["panel2"])
        row3.pack(fill="x", pady=(10, 0))
        for text, cmd in (("UNLOCK HARD", self.hard_unlock), ("CLEAR HARD", self.hard_clear),
                          ("RESET HARD", self.hard_reset),
                          ("TROPHY SCREEN >", self.trophy_screen)):
            RetroButton(row3, text, cmd, kind="bad", font=self.F["small"]).pack(
                side="left", padx=(0, 6))
        row2 = tk.Frame(body, bg=C["panel2"])
        row2.pack(fill="x", pady=(10, 0))
        RetroButton(row2, "CLOSE", self.close, kind="secondary",
                    font=self.F["btn"]).pack(side="left")
        RetroButton(row2, "APPLY", self.apply, kind="blue",
                    font=self.F["btn"]).pack(side="left", padx=(8, 0))
        RetroButton(row2, "APPLY + CONGRATS >", self.apply_and_congrats,
                    font=self.F["btn"]).pack(side="left", padx=(8, 0))

    # ----------------------------------------------------------------- values
    def _values(self):
        out = {}
        for pid, var in self.vars.items():
            try:
                v = float(var.get())
            except ValueError:
                v = 0.0
            v = max(0.0, min(float(MAX_SCORES[pid]), v))
            out[pid] = int(v) if v == int(v) else v
        return out

    def _update_total(self):
        if not hasattr(self, "total_lbl"):          # still building the rows
            return
        vals = self._values()
        total = sum(MAX_SCORES[lid] for lid in progress.LEVEL_IDS)
        self.total_lbl.config(text="TOTAL  %s / %s" % (fmt_points(sum(vals.values())),
                                                      fmt_points(total)))

    def _fill(self, full):
        for pid, var in self.vars.items():
            var.set(fmt_points(MAX_SCORES[pid] if full else 0))

    # ------------------------------------------------------------------ apply
    def apply(self):
        sv = self.save
        seed = str(sv.seed)
        levels = sv.data["levels"]
        for pid, v in self._values().items():
            mx = MAX_SCORES[pid]
            if v <= 0:
                levels.pop(pid, None)
                continue
            if not progress.passed(v, mx, pid):
                levels[pid] = {"failed": True, "score": v, "max_score": mx}
                continue
            extra = {}
            if pid == "level1a":
                extra = dict(ones=g.TimingSimulator(student_id=seed).ones, seed=seed)
            elif pid in ("level2a", "level3a"):
                target = sim.Target(sim.seed_from_student_id(seed))
                extra = dict(key="".join(str(b) for b in target.key_bits), seed=seed)
            if pid in progress.TRACE_PARTS:
                answer = extra.get("ones", extra.get("key"))       # solved on the last try
                extra.update(bits_done=True, attempt=4 - int(v), guesses=[answer])
            elif pid.endswith("b"):
                lvl = pid[:-1]
                extra.update(question=0, answer=question_pools.SAMPLES[lvl][0])
            levels[pid] = {"completed": True, "failed": False, "score": v,
                           "max_score": mx, **extra}
        sv.data["flags"].pop("congrats_perfect", None)
        sv.save()
        self.total_lbl.config(text=self.total_lbl.cget("text") + "   - SAVED")

    # -------------------------------------------------------------- hard mode
    def hard_unlock(self):
        self.save.unlock_hard()
        self.close()
        self.app.show_menu()

    def hard_clear(self):
        self.save.unlock_hard()
        for lid in progress.HARD_LEVELS:
            self.save.hard_clear(lid, time_left=0)
        self.close()
        self.app.show_menu(message="DEV: ALL HARD LEVELS CLEARED (TROPHY)")

    def trophy_screen(self):
        """Clear every hard level (as CLEAR HARD) and show the trophy screen."""
        self.save.unlock_hard()
        for lid in progress.HARD_LEVELS:
            self.save.hard_clear(lid, time_left=0)
        self.close()
        self.app.show_trophy()

    def hard_reset(self):
        self.save.data.pop("hard", None)
        self.save.save()
        self.close()
        self.app.show_menu(message="DEV: HARD MODE RESET")

    def apply_and_congrats(self):
        self.apply()
        self.close()
        self.app.show_congrats()

    # ----------------------------------------------------------- open / close
    def show(self):
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()
        self.focus_set()

    def close(self):
        self.destroy()
        self.on_close()
