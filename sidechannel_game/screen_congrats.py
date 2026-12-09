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
green, with pixel confetti falling over it.

TINKER: the wording is in PERFECT_TEXT / PASSED_TEXT below.
"""

import random
import tkinter as tk

import audio
import scene_art
from progress import LEVELS, fmt_points, level_name
from retro import C, RetroButton, array_to_photo, panel, pixel_label, px

MIN_W, MIN_H = scene_art.SCENE_W, scene_art.SCENE_H

PERFECT_TEXT = (
    "You finished every level with full marks, without needing a single hint! "
    "Timing, power traces and averaging out the noise: you read the secret key "
    "using nothing but side channels."
)
PASSED_TEXT = (
    "You passed every level and the lock is open!\n\n"
    "CHALLENGE: go back and finish every level with maximum points. On the menu, "
    "parts without full marks have a red retry arrow next to their name."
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

        self.form = tk.Frame(self.canvas, bg=C["bg"])
        body = panel(self.form, None, F, fill="both", expand=True)
        if self.perfect:
            body.outer.config(bg=C["good"])
        pixel_label(body, "CONGRATULATIONS!", zoom=4,
                    color="good" if self.perfect else "amber", bg="panel",
                    shadow=None).pack(anchor="w")
        tk.Label(body, text="PERFECT RUN - NO HINTS NEEDED" if self.perfect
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
        self.canvas.bind("<Configure>", self._on_resize)
        audio.play("correct")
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
        self.render()

    def render(self):
        w, h = self.size
        led = (self.tick // 6) % 2 == 0                         # LED blinks green
        buf = scene_art.build_backdrop(w, h, led_on=led, unlocked=True)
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
