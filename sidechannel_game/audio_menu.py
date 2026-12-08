"""
audio_menu.py -- the pause / audio menu that opens when ESC is pressed inside
a level (Introduction, Levels 1-3, Review).

Everything behind it is covered by an opaque black wall; in the middle is a
small card with the SOUND FX and MUSIC toggles and a RESUME button. ESC (or
RESUME) closes it again. The toggles are the same settings as the two icons
in the top-right corner of the main menu.

retro_game.App owns the ESC key: it closes this menu if it is open, otherwise
closes a level's pop-up if one is showing, otherwise opens this menu.
"""

import tkinter as tk

import audio
from retro import C, RetroButton, px

WALL = "#000000"            # the opaque wall behind the card


class AudioMenu(tk.Frame):
    def __init__(self, master, app, on_close):
        super().__init__(master, bg=WALL)
        self.app, self.save, self.F = app, app.save, app.fonts
        self.on_close = on_close
        self._prev_focus = master.focus_get()

        box = tk.Frame(self, bg=C["amber"])
        box.place(relx=0.5, rely=0.5, anchor="center")
        inner = tk.Frame(box, bg=C["panel2"])
        inner.pack(fill="both", expand=True, padx=3, pady=3)
        body = tk.Frame(inner, bg=C["panel2"])
        body.pack(fill="both", expand=True, padx=px(34), pady=px(24))

        tk.Label(body, text="PAUSED", bg=C["panel2"], fg=C["amber"],
                 font=self.F["label"]).pack(anchor="w")
        tk.Label(body, text="Audio", bg=C["panel2"], fg=C["text"],
                 font=self.F["h1"]).pack(anchor="w", pady=(2, 16))

        grid = tk.Frame(body, bg=C["panel2"])
        grid.pack(fill="x")
        self.buttons = {}
        for row, (key, name) in enumerate((("sfx", "SOUND FX"), ("music", "MUSIC"))):
            tk.Label(grid, text=name, bg=C["panel2"], fg=C["text"], font=self.F["h2"],
                     anchor="w").grid(row=row, column=0, sticky="w", padx=(0, px(40)),
                                      pady=6)
            btn = RetroButton(grid, "", lambda k=key: self.toggle(k), font=self.F["btn"],
                              sound=None, width=5)
            btn.grid(row=row, column=1, sticky="e", pady=6)
            self.buttons[key] = btn
        grid.grid_columnconfigure(0, weight=1)
        self._refresh()

        tk.Label(body, text="Press ESC to return to the level.", bg=C["panel2"],
                 fg=C["muted"], font=self.F["small"]).pack(anchor="w", pady=(18, 10))
        RetroButton(body, "RESUME", self.close, font=self.F["btn"]).pack(anchor="e")

    def _refresh(self):
        for key, btn in self.buttons.items():
            on = self.save.setting(key)
            btn.config(text="ON" if on else "OFF")
            btn.set_kind("good" if on else "secondary")

    def toggle(self, key):
        on = self.save.toggle_setting(key)
        if key == "music":
            audio.set_music(on)
        audio.play("click")                  # silent when SOUND FX was just turned off
        self._refresh()

    def show(self):
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.lift()
        self.focus_set()                     # typing no longer reaches the level
        try:
            self.grab_set()                  # clicks can't reach the level either
        except tk.TclError:
            pass

    def close(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        prev = self._prev_focus
        self.destroy()
        try:
            if prev is not None and prev.winfo_exists():
                prev.focus_set()
        except tk.TclError:
            pass
        self.on_close()
