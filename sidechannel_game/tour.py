"""
tour.py -- the step-by-step HOW TO PLAY tour of the level screens (Levels
1-3). Each step highlights one panel of the lab and shows a card beside it.

A screen that uses it inherits TourMixin and provides:
    TOUR_FLAG       the save flag that marks the tour as seen (it starts by
                    itself the first time the lab opens)
    tour_ready()    True while the lab view (the panels to highlight) exists
    _tour_steps()   [(panel frame or None, title, text), ...]; a step whose
                    panel isn't on screen is skipped, None = centred card
and sets self.tour = None in __init__.
"""

import tkinter as tk

from retro import C, Pips, RetroButton, px


class TourMixin:
    TOUR_FLAG = None

    def tour_ready(self):
        return False

    def _tour_steps(self):
        return []

    def start_tour(self):
        if not self.tour_ready():
            return                                  # not in the lab view
        self.end_tour()
        self.save.set_flag(self.TOUR_FLAG)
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

