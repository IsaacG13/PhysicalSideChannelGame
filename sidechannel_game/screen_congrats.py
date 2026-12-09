"""
screen_congrats.py -- the screen shown after the REVIEW once every level has
been passed, instead of going straight back to the menu.

  * Every level with full marks: a big congratulations for finishing the whole
    game perfectly, without any hints.
  * Every level passed, but not all with full marks: congratulations, plus a
    challenge to go back and get maximum points everywhere.

It is also shown once (from retro_game.App.show_menu) when a later retry is
what completes the perfect run.

The backdrop is the menu's room with the padlock open and the LED blinking
green, with pixel confetti falling over it. A perfect run also gets a panel
on the right that offers HARD MODE (screen_hard.py); a run that is not yet
perfect is told that a harder challenge is waiting. A jingle plays on arrival
(win_perfect / win_passed).

TINKER: the wording is in PERFECT_TEXT / PASSED_TEXT / HARD_TEXT below.
"""

import random
import tkinter as tk

import audio
import scene_art
from progress import LEVELS, fmt_points, level_name
from retro import C, RetroButton, array_to_photo, panel, pixel_label, px, rgb

MIN_W, MIN_H = scene_art.SCENE_W, scene_art.SCENE_H

PERFECT_TEXT = (
    "You finished every level with full marks! "
    "Timing, power traces and averaging out the noise: you read the secret key "
    "using nothing but side channels.\n\n"
    "Think you can do it under pressure? Hard mode is waiting on the right."
)
PASSED_TEXT = (
    "You passed every level and the lock is open!\n\n"
    "CHALLENGE: Score perfect on every level. On the menu, "
    "parts without full marks have a red retry arrow next to their name.\n\n"
    "Rumor has it that a perfected save unlocks a special challenge..."
)
HARD_TEXT = (
    "The lock has been upgraded. In hard mode you replay the three trace "
    "challenges with:\n\n"
    "  - time-constrained levels\n"
    "  - one attempt, no hints\n"
    "  - no briefing or specs in the level:\n"
    "    S and M are seeded, so note them\n"
    "    down from the specs box on the menu\n"
    "  - 20% more noise\n\n"
    "Clear all three to win a trophy. Your normal progress is kept and may "
    "be returned to from the main menu."
)

TROPHY_TEXT = (
    "Three hard levels against the clock, with one attempt each and no hints: "
    "you have proved your knowledge of timing, simple power analysis and SNR.\n\n"
    "This trophy is yours. With it you can now manually reseed from the main menu "
    "without losing your progress, or reset it all to try again."
)

CONFETTI = [(255, 196, 64), (90, 255, 120), (80, 200, 255), (255, 110, 160), (245, 240, 220)]
FRAME_MS = 90


class CongratsScreen(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C["bg"])
        self.app, self.save, F = app, app.save, app.fonts
        self.perfect = self.save.all_perfect(real=True)
        got, total = self.save.total_score(real=True)

        self.canvas = tk.Canvas(self, bg=C["bg"], highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.image_id = self.canvas.create_image(0, 0, anchor="nw")
        self.photo, self.zoom, self.size = None, 3, (MIN_W, MIN_H)
        self.tick, self.flakes, self._job = 0, [], None
        self.table_trophy = self.save.has_trophy

        self.form = tk.Frame(self.canvas, bg=C["bg"])
        body = panel(self.form, None, F, fill="both", expand=True)
        if self.perfect:
            body.outer.config(bg=C["good"])
        pixel_label(body, "CONGRATULATIONS!", zoom=4,
                    color="good" if self.perfect else "amber", bg="panel",
                    shadow=None).pack(anchor="w")
        tk.Label(body, text="PERFECT RUN" if self.perfect
                 else "GAME COMPLETE", bg=C["panel"], fg=C["amber_hi"],
                 font=F["label"]).pack(anchor="w", pady=(6, 0))
        tk.Label(body, text=PERFECT_TEXT if self.perfect else PASSED_TEXT,
                 bg=C["panel"], fg=C["text"], font=F["body"], justify="left",
                 wraplength=px(520)).pack(anchor="w", pady=(10, 12))

        # score per level, with what is still missing
        table = tk.Frame(body, bg=C["panel"])
        table.pack(anchor="w", fill="x")
        for row, (lid, _) in enumerate(LEVELS):
            res = self.save.result(lid, real=True) or (0, 0)
            full = self.save.is_perfect(lid, real=True)
            tk.Label(table, text=level_name(lid), bg=C["panel"], fg=C["text"],
                     font=F["small"], anchor="w").grid(row=row, column=0, sticky="w")
            tk.Label(table, text="%s / %s" % (fmt_points(res[0]), fmt_points(res[1])), bg=C["panel"],
                     fg=C["good"] if full else C["warn"], font=F["small"],
                     anchor="e").grid(row=row, column=1, sticky="e", padx=(px(30), 0))
        tk.Label(table, text="TOTAL", bg=C["panel"], fg=C["amber"],
                 font=F["label"], anchor="w").grid(row=len(LEVELS), column=0, sticky="w",
                                                   pady=(6, 0))
        tk.Label(table, text="%s / %s" % (fmt_points(got), fmt_points(total)), bg=C["panel"],
                 fg=C["good"] if self.perfect else C["amber_hi"], font=F["label"],
                 anchor="e").grid(row=len(LEVELS), column=1, sticky="e", pady=(6, 0))

        RetroButton(body, "BACK TO MENU", self.app.show_menu, kind="primary",
                    font=F["btn"]).pack(anchor="w", pady=(16, 0))

        self.win_id = self.canvas.create_window(0, 0, window=self.form, anchor="w")
        self.hard_id = None
        if self.perfect:                          # the way into hard mode, on the right
            self.hard_form = tk.Frame(self.canvas, bg=C["bg"])
            hb = panel(self.hard_form, None, F, fill="both", expand=True)
            hb.outer.config(bg=C["bad"])
            pixel_label(hb, "HARD MODE", zoom=4, color="bad", bg="panel",
                        shadow=None).pack(anchor="w")
            tk.Label(hb, text=HARD_TEXT, bg=C["panel"], fg=C["text"], font=F["body"],
                     justify="left", wraplength=px(430)).pack(anchor="w", pady=(10, 12))
            RetroButton(hb, "PLAY HARD MODE >" if self.save.hard_unlocked
                        else "UNLOCK HARD MODE >", self.app.enter_hard_mode, kind="bad",
                        font=F["btn"]).pack(anchor="w")
            self.hard_id = self.canvas.create_window(0, 0, window=self.hard_form, anchor="w")
        self.canvas.bind("<Configure>", self._on_resize)
        audio.play("win_perfect" if self.perfect else "win_passed")
        self._job = self.after(FRAME_MS, self._animate)

    # ----------------------------------------------------------------- drawing
    def _on_resize(self, event):
        self.zoom = max(1, min(event.width // MIN_W, event.height // MIN_H))
        w = max(MIN_W, -(-event.width // self.zoom))            # art fills the window
        h = max(MIN_H, -(-event.height // self.zoom))
        if (w, h) != self.size or not self.flakes:
            self.size = (w, h)
            rnd = random.Random(7)
            n = (60 if self.perfect else 30) * w // MIN_W
            self.flakes = [[rnd.uniform(0, w), rnd.uniform(-h, h), rnd.uniform(0.6, 1.6),
                            rnd.choice(CONFETTI)] for _ in range(n)]
        self.canvas.coords(self.win_id, 14 * self.zoom, event.height // 2)
        if self.hard_id is not None:              # right beside the congratulations box
            self.form.update_idletasks()
            self.canvas.coords(self.hard_id, 14 * self.zoom + self.form.winfo_reqwidth()
                               + px(28), event.height // 2)
        self.render()

    def render(self):
        w, h = self.size
        led = (self.tick // 6) % 2 == 0                         # LED blinks green
        buf = scene_art.build_backdrop(w, h, led_on=led, unlocked=True,
                                       trophy=self.table_trophy, frame=self.tick // 3)
        for x, y, _, color in self.flakes:
            xi, yi = int(x), int(y)
            if 0 <= xi < w - 1 and 0 <= yi < h - 1:
                buf[yi:yi + 2, xi:xi + 2] = color
        self.photo = array_to_photo(buf, self.zoom)
        self.canvas.itemconfig(self.image_id, image=self.photo)

    def _animate(self):
        self.tick += 1
        w, h = self.size
        for f in self.flakes:
            f[1] += f[2]
            f[0] += 0.4 if (self.tick + int(f[2] * 10)) % 20 < 10 else -0.4
            if f[1] > h:
                f[1] -= h + 4
        try:
            self.render()
            self._job = self.after(FRAME_MS, self._animate)
        except tk.TclError:
            pass

    # ------------------------------------------------------------------ events
    def on_escape(self):
        self.app.show_menu()

    def destroy(self):
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except tk.TclError:
                pass
        super().destroy()


def trophy_photo(zoom, bg="panel"):
    """The menu's pixel trophy (scene_art.TROPHY), enlarged, on a `bg` background."""
    import numpy as np
    rows = scene_art.TROPHY
    arr = np.zeros((len(rows), len(rows[0]), 3), dtype=np.uint8)
    arr[:, :] = rgb(bg)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in scene_art.TROPHY_PALETTE:
                arr[y, x] = scene_art.TROPHY_PALETTE[ch]
    return array_to_photo(arr, zoom)


class TrophyScreen(CongratsScreen):
    """Shown once, after the last hard level is cleared (and from Dev Tools):
    hands over the trophy. Its only button, TAKE THE TROPHY, goes to the menu,
    where the trophy then sits on the table."""

    def __init__(self, master, app):
        tk.Frame.__init__(self, master, bg=C["bg"])
        self.app, self.save, F = app, app.save, app.fonts
        self.perfect = True                       # full confetti
        self.canvas = tk.Canvas(self, bg=C["bg"], highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.image_id = self.canvas.create_image(0, 0, anchor="nw")
        self.photo, self.zoom, self.size = None, 3, (MIN_W, MIN_H)
        self.tick, self.flakes, self._job = 0, [], None
        self.table_trophy = False                 # it is in your hands, not on the table
        self.hard_id = None

        self.form = tk.Frame(self.canvas, bg=C["bg"])
        body = panel(self.form, None, F, fill="both", expand=True)
        body.outer.config(bg=C["amber"])
        pixel_label(body, "HARD MODE CLEARED!", zoom=4, color="amber", bg="panel",
                    shadow=None).pack(anchor="w")
        tk.Label(body, text="TROPHY EARNED", bg=C["panel"], fg=C["amber_hi"],
                 font=F["label"]).pack(anchor="w", pady=(6, 0))
        row = tk.Frame(body, bg=C["panel"])
        row.pack(anchor="w", fill="x", pady=(14, 6))
        self.trophy_img = trophy_photo(max(4, int(round(px(8)))))
        tk.Label(row, image=self.trophy_img, bg=C["panel"], bd=0).pack(
            side="left", anchor="n", padx=(px(10), px(30)))
        tk.Label(row, text=TROPHY_TEXT, bg=C["panel"], fg=C["text"], font=F["body"],
                 justify="left", wraplength=px(470)).pack(side="left", anchor="n")
        RetroButton(body, "TAKE THE TROPHY", self.take, kind="primary",
                    font=F["btn"]).pack(anchor="e", pady=(16, 0))

        self.win_id = self.canvas.create_window(0, 0, window=self.form, anchor="center")
        self.canvas.bind("<Configure>", self._on_resize)
        audio.play("win_perfect")                 # both victory tunes at once
        audio.play("win_passed")
        self._job = self.after(FRAME_MS, self._animate)

    def _on_resize(self, event):
        super()._on_resize(event)
        self.canvas.coords(self.win_id, event.width // 2, event.height // 2)

    def take(self):
        self.save.data["flags"].pop("trophy_pending", None)
        self.save.save()
        self.app.show_menu()

    def on_escape(self):
        """No way out but taking the trophy."""
