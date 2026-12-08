"""
audio_menu.py -- the pause / audio menu that opens when ESC is pressed inside
a level (Introduction, Levels 1-3, Review).

Everything behind it is covered by an opaque black wall; in the middle is a
small card with the SOUND FX and MUSIC toggles and a RESUME button. ESC (or
RESUME) closes it again. The toggles are the same pixel icons (and the same
settings) as the two in the top-right corner of the main menu.

retro_game.App owns the ESC key: it closes this menu if it is open, otherwise
closes a level's pop-up if one is showing, otherwise opens this menu.
"""

import tkinter as tk

import numpy as np

import audio
import retro
from retro import C, RetroButton, array_to_photo, px
from screen_menu import TOGGLE_SPRITES, draw_toggle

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
            icon = tk.Label(grid, bg=C["panel2"], bd=0, highlightthickness=0,
                            cursor="hand2")
            icon.grid(row=row, column=1, sticky="e", pady=6)
            icon.bind("<Button-1>", lambda e, k=key: self.toggle(k))
            icon.bind("<Enter>", lambda e, k=key: self._hover(k))
            icon.bind("<Leave>", lambda e: self._hover(None))
            self.buttons[key] = icon
        grid.grid_columnconfigure(0, weight=1)
        self.hot = None
        self._refresh()

        RetroButton(body, "RESUME", self.close, font=self.F["btn"]).pack(anchor="e",
                                                                        pady=(18, 0))

    def _hover(self, key):
        self.hot = key
        self._refresh()

    def _refresh(self):
        """Redraw both toggles with the main menu's pixel icons."""
        zoom = max(2, int(round(4 * retro.UI["scale"])))
        for key, icon in self.buttons.items():
            _, sw, sh = TOGGLE_SPRITES[key]
            buf = np.zeros((sh + 6, sw + 6, 3), dtype=np.uint8)
            draw_toggle(buf, 0, 0, key, self.save.setting(key), hot=self.hot == key)
            icon.image = array_to_photo(buf, zoom)
            icon.config(image=icon.image)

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
