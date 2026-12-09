"""
screen_menu.py -- the main menu.

A dark room, a lamp, a table with the smart-lock board on it, the game title
in big pixel letters, and the five levels listed underneath.

How it works: the whole screen is one small pixel image (see scene_art.py)
that is redrawn whenever something changes (hover, selection, blinking LED)
and shown enlarged by a whole-number zoom. Menu text is drawn into that image
with the built-in pixel font, so it looks the same on every operating system.

Controls: mouse (hover + click) or keyboard (Up / Down / Enter; Esc closes the
level pop-up). Choosing Level 1, 2 or 3 opens a pop-up with its two parts (A trace
challenge, B short response), each with a retry arrow or a check mark.

Also on the menu: SOUND / MUSIC icons (top right), the DEV MODE button that
unlocks every level for testing (temporary), and a hint that ESC opens the
audio menu inside a level. Once every level is passed the padlock is drawn
open and the board's LED blinks green instead of red.

HARD MODE (unlocked by a perfect game): a HARD MODE / NORMAL MODE button next
to NEW GAME switches the menu. In hard mode the title reads "ATTACK! - HARD"
in red, the lamp glows red, the padlock is locked again, the device specs
(S and M, seeded) are shown on the right, and only the trace challenges of
Levels 1-3 can be played (everything else is marked out in red). Clearing
all three puts a sparkling trophy on the table, in both modes.

TINKER: layout numbers are at the top of the file. Level names and the
unlock order live in progress.py (LEVELS).
"""

import time
import tkinter as tk

import numpy as np

import audio
import pixelfont
import scene_art
from progress import HARD_LEVELS, LEVELS, SUBLEVELS, level_name
from retro import C, array_to_photo, rgb

MIN_W, MIN_H = scene_art.SCENE_W, scene_art.SCENE_H   # smallest design size (art pixels)

# --- layout (logical pixels) -------------------------------------------------
TITLE_X = 14
TITLE_Y1, TITLE_Y2 = 10, 36
LIST_X = 24                  # where level names start
LIST_Y = 66                  # y of the first level name
LIST_PITCH = 19              # vertical distance between levels
MESSAGE_Y = 161
MESSAGE_MAX_W = 196          # long messages wrap so they stay clear of the board art
BOTTOM_FROM_EDGE = 11        # the SEED / NEW GAME row sits this far above the bottom
DEV_Y = 40                   # DEV MODE toggle (right edge, beside "ATTACK!")
HARD_DEV_Y = 62              # ... in hard mode, below the longer title
SPECS_ABOVE_TABLE = 34       # hard mode: the device-specs box, above the board
FRAME_MS = 275               # animation step (trophy sparkle); the LED blinks every 2
ESC_HINT_Y = 58              # "press esc ..." hint (right edge, above the board)
ESC_HINT = ["PRESS ESC WHEN IN", "A LEVEL TO OPEN", "THE AUDIO MENU"]

# --- colours -------------------------------------------------------------------
INK = (10, 6, 20)
AMBER, AMBER_HI, AMBER_DK = rgb("amber"), rgb("amber_hi"), (150, 62, 0)
CYAN, CYAN_DK = rgb("cyan"), (18, 78, 120)
CREAM, MUTED, DIM = rgb("text"), rgb("muted"), rgb("dim")
GOOD, BAD = rgb("good"), rgb("bad")
RED, RED_DK, RED_DIM = (255, 72, 72), (120, 16, 24), (170, 60, 66)   # hard mode

LOCK_ICON = [        # 5x7 padlock shown next to locked levels
    ".###.",
    "#...#",
    "#...#",
    "#####",
    "##.##",
    "##.##",
    "#####",
]
CHECK_ICON = [       # 7x7 tick shown next to completed levels
    ".......",
    "......#",
    ".....##",
    "#...##.",
    "##.##..",
    ".###...",
    "..#....",
]
SPEAKER_ICON = [     # 11x9
    "...#.......",
    "..##..#....",
    "####...#.#.",
    "####.#..#.#",
    "####.#..#.#",
    "####...#.#.",
    "..##..#....",
    "...#.......",
]
MUSIC_ICON = [       # 9x8
    "..#######",
    "..#.....#",
    "..#.....#",
    "..#.....#",
    "..#.....#",
    ".##....##",
    "###...###",
    ".#.....#.",
]


RETRY_ICON = [       # 9x8 red circular arrow: retry a part that wasn't perfect
    "..####.#.",
    ".#....##.",
    "#....###.",
    "#........",
    "#.......#",
    "#.......#",
    ".#.....#.",
    "..#####..",
]
RETRY_CONFIRM = ["RETRY LEVEL? THIS WILL", "ERASE YOUR PREVIOUS ATTEMPT"]
POPUP_ROW = 21               # vertical distance between the parts in the pop-up

TOGGLE_SPRITES = {"sfx": (SPEAKER_ICON, 11, 8), "music": (MUSIC_ICON, 9, 8)}
PANEL = (22, 17, 44)         # fill of the small pixel boxes
EDGE = (91, 75, 154)


def box(buf, x0, y0, x1, y1, edge, fill=PANEL):
    """A filled pixel box with a 1-pixel border."""
    buf[y0:y1 + 1, x0:x1 + 1] = fill
    buf[y0, x0:x1 + 1] = edge
    buf[y1, x0:x1 + 1] = edge
    buf[y0:y1 + 1, x0] = edge
    buf[y0:y1 + 1, x1] = edge


def draw_toggle(buf, x, y, key, on, hot=False):
    """Draw the SOUND ("sfx") or MUSIC toggle with its top-left corner at x, y.
    Muted shows a red cross. Returns the box (x0, y0, x1, y1). Also used by the
    ESC audio menu (audio_menu.py)."""
    sprite, sw, sh = TOGGLE_SPRITES[key]
    x0, y0, x1, y1 = x, y, x + sw + 5, y + sh + 5
    box(buf, x0, y0, x1, y1, AMBER if hot else EDGE)
    ix, iy = x + 3, y + 3
    color = (AMBER_HI if hot else CREAM) if on else DIM
    pixelfont.draw_bitmap(buf, ix, iy, sprite, {"#": color})
    if not on:                                  # red cross = muted
        for k in range(sw):
            yy = iy + int(k * (sh - 1) / max(1, sw - 1))
            buf[yy, ix + k] = BAD
            buf[iy + (sh - 1) - (yy - iy), ix + k] = BAD
    return x0, y0, x1, y1


class MenuScreen(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C["bg"])
        self.app = app
        self.save = app.save

        self.canvas = tk.Canvas(self, bg=C["bg"], highlightthickness=0, bd=0,
                                takefocus=True)
        self.canvas.pack(fill="both", expand=True)
        self.image_id = self.canvas.create_image(0, 0, anchor="nw")

        self.zoom = 3                       # screen pixels per art pixel
        self.sw, self.sh = MIN_W, MIN_H     # current art size (grows with the window)
        self.photo = None
        self.led_on = True
        self.frame = 0                      # animation counter (trophy sparkle)
        self.hard = self.save.hard_active   # showing the hard-mode menu?
        self.specs_flash_until = 0.0
        if self.hard and self.save.hard.pop("reseeded", None):
            self.specs_flash_until = time.time() + 6.0     # new S / M: draw attention
            self.save.save()
        self.hit = []                       # [(kind, key, x0, y0, x1, y1)]
        self.message, self.message_until = "", 0.0
        self.confirm_until = 0.0            # "click NEW GAME again" window
        self.hover_icon = None
        self.popup = None                   # the level pop-up (parts A / B) while open
        self._after_ids = []                # one-shot timers (cancelled on destroy)
        self._blink_id = None               # the repeating LED blink timer

        # start with the first level that is unlocked but not yet completed
        self.sel = 0
        for i, (lid, _) in enumerate(LEVELS):
            if self.hard:
                if lid in HARD_LEVELS and not self.save.hard_cleared(lid):
                    self.sel = i
                    break
            elif self.save.is_unlocked(lid) and not self.save.is_complete(lid):
                self.sel = i
                break
        else:
            self.sel = 1 if self.hard else len(LEVELS) - 1

        self.canvas.bind("<Configure>", self._on_resize)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", lambda e: self._set_hover(None, None))
        self.canvas.bind("<Button-1>", self._on_click)
        for key in ("<Up>", "<Down>", "<Return>", "<space>", "<KP_Enter>"):
            self.canvas.bind(key, self._on_key)
        self.after(50, self.canvas.focus_set)
        self._blink()

    # ---------------------------------------------------------------- drawing
    def _compose(self):
        """Draw the backdrop plus all menu text into one pixel image."""
        unlocked = self.save.has_trophy if self.hard else self.save.all_complete
        buf = scene_art.build_backdrop(self.sw, self.sh, self.led_on, unlocked=unlocked,
                                       hard=self.hard, trophy=self.save.has_trophy,
                                       frame=self.frame)
        self.hit = []
        bottom_y = self.sh - BOTTOM_FROM_EDGE

        # title
        pixelfont.draw_text(buf, TITLE_X, TITLE_Y1, "SIDE-CHANNEL", AMBER, scale=3,
                            outline=INK, shadow=AMBER_DK, shadow_offset=2)
        if self.hard:
            x = TITLE_X                    # "ATTACK! -HARD": hyphen tight on HARD
            for part, gap in (("ATTACK!", 9), ("-", 3), ("HARD", 0)):
                pixelfont.draw_text(buf, x, TITLE_Y2, part, RED, scale=3,
                                    outline=INK, shadow=RED_DK, shadow_offset=2)
                x += pixelfont.text_size(part, scale=3)[0] + gap
        else:
            pixelfont.draw_text(buf, TITLE_X, TITLE_Y2, "ATTACK!", CYAN, scale=3,
                                outline=INK, shadow=CYAN_DK, shadow_offset=2)

        # the five levels
        for i, (lid, name) in enumerate(LEVELS):
            self._draw_level(buf, i, lid, name)

        # transient message line
        now = time.time()
        if self.message:
            lines = self._wrap(self.message)
            y = min(MESSAGE_Y, bottom_y - 3 - 9 * len(lines))   # never over the seed row
            for line in lines:
                pixelfont.draw_text(buf, LIST_X - 12, y, line, AMBER_HI, outline=INK)
                y += 9
        # bottom bar: seed + new game
        seed_text = "SEED " + str(self.save.seed or "-")
        pixelfont.draw_text(buf, 12, bottom_y, seed_text, MUTED, outline=INK)
        sx = 12 + pixelfont.text_size(seed_text)[0] + 14
        confirming = now < self.confirm_until
        if not confirming:
            label = "NEW GAME"
        elif self.save.has_trophy:          # the trophy keeps every level open
            label = "DOES NOT ERASE PROGRESS - CLICK AGAIN?"
        else:
            label = "ERASE PROGRESS? CLICK AGAIN"
        hot = self.hover_icon == "new"
        color = BAD if confirming else (AMBER_HI if hot else AMBER)
        w, h = pixelfont.text_size(label)
        nx, ny = sx, bottom_y
        if nx + w > self.sw - 4:                        # too long: one row up
            nx, ny = 12, bottom_y - 11
        pixelfont.draw_text(buf, nx, ny, label, color, outline=INK)
        self.hit.append(("new", None, nx - 2, ny - 3, nx + w + 2, ny + h + 3))
        if self.save.hard_unlocked and not confirming:   # switch normal / hard mode
            label = "NORMAL MODE" if self.hard else "HARD MODE"
            mw = pixelfont.text_size(label)[0]
            mx, my = sx + w + 14, bottom_y
            if mx + mw > self.sw - 4:                   # long seed: one row up
                mx, my = 12, bottom_y - 11
            hot = self.hover_icon == "mode"
            color = AMBER_HI if hot else (CYAN if self.hard else RED)
            pixelfont.draw_text(buf, mx, my, label, color, outline=INK)
            self.hit.append(("mode", None, mx - 2, my - 3, mx + mw + 2, my + h + 3))

        self._draw_icons(buf)
        self._draw_dev_toggle(buf)
        if self.hard:
            self._draw_specs(buf)
        else:
            for k, line in enumerate(ESC_HINT):            # small right-aligned hint
                tw = pixelfont.text_size(line)[0]
                pixelfont.draw_text(buf, self.sw - 6 - tw, ESC_HINT_Y + k * 9, line, MUTED,
                                    outline=INK)
        if self.popup is not None:
            self._draw_popup(buf)
        return buf

    def _draw_specs(self, buf):
        """Hard mode: the seeded device specs, in a small box under the lamp,
        right above the board. It flashes for a few seconds after a reseed."""
        t_s, ratio = self.save.hard_specs
        lines = ["DEVICE SPECS", "M: %.2f" % ratio, "S: %d µs" % t_s]
        tw = max(pixelfont.text_size(t)[0] for t in lines)
        lay = scene_art.layout(self.sw, self.sh)
        x0 = lay["lamp_x"] - (tw + 7) // 2
        x1 = x0 + tw + 7
        top = lay["table_y"] - SPECS_ABOVE_TABLE
        y0, y1 = top - 4, top + 9 * len(lines) + 1
        flash = time.time() < self.specs_flash_until and self.led_on
        box(buf, x0, y0, x1, y1, AMBER_HI if flash else RED, fill=(40, 8, 16))
        for k, line in enumerate(lines):
            pixelfont.draw_text(buf, x0 + 4, top + 9 * k, line,
                                RED if k == 0 else CREAM)

    def _draw_dev_toggle(self, buf):
        """DEV MODE button (temporary, for testing): unlocks every level."""
        on = self.save.dev_mode
        hot = self.hover_icon == "dev"
        label = "DEV MODE: " + ("ON" if on else "OFF")
        tw, th = pixelfont.text_size(label)
        x = self.sw - 6 - tw
        dy = HARD_DEV_Y if self.hard else DEV_Y
        bx0, by0, bx1, by1 = x - 3, dy - 3, x + tw + 2, dy + th + 2
        buf[by0:by1 + 1, bx0:bx1 + 1] = (60, 14, 22) if on else (22, 17, 44)
        edge = AMBER if hot else (BAD if on else (91, 75, 154))
        buf[by0, bx0:bx1 + 1] = edge
        buf[by1, bx0:bx1 + 1] = edge
        buf[by0:by1 + 1, bx0] = edge
        buf[by0:by1 + 1, bx1] = edge
        color = AMBER_HI if hot else (BAD if on else MUTED)
        pixelfont.draw_text(buf, x, dy, label, color)
        self.hit.append(("dev", None, bx0, by0, bx1, by1))
        if on:                                   # DEV TOOLS: set scores, see congrats
            label = "DEV TOOLS"
            hot = self.hover_icon == "devtools"
            tw, th = pixelfont.text_size(label)
            x = bx0 - 6 - tw
            tx0, ty0, tx1, ty1 = x - 3, dy - 3, x + tw + 2, dy + th + 2
            buf[ty0:ty1 + 1, tx0:tx1 + 1] = (60, 14, 22)
            edge = AMBER if hot else BAD
            buf[ty0, tx0:tx1 + 1] = edge
            buf[ty1, tx0:tx1 + 1] = edge
            buf[ty0:ty1 + 1, tx0] = edge
            buf[ty0:ty1 + 1, tx1] = edge
            pixelfont.draw_text(buf, x, dy, label, AMBER_HI if hot else BAD)
            self.hit.append(("devtools", None, tx0, ty0, tx1, ty1))

    def _highlight(self, buf, y, x1):
        y0, y1 = y - 3, y + 16
        region = buf[y0:y1 + 1, 8:x1]
        region[:] = (region * 0.35 + np.array((38, 30, 78)) * 0.65).astype(np.uint8)
        buf[y0:y1 + 1, 8:10] = AMBER
        pixelfont.draw_text(buf, 13, y + 1, ">", AMBER_HI)

    def _draw_hard_level(self, buf, i, lid, name, y, selected, name_w):
        """Hard mode: Levels 1-3 (trace challenge only) say HARD; everything
        else is marked out in red."""
        if lid not in HARD_LEVELS:
            if selected:
                self._highlight(buf, y, LIST_X + name_w + 34)
            pixelfont.draw_text(buf, LIST_X, y, name, RED if selected else RED_DIM)
            buf[y + 3, LIST_X - 1:LIST_X + name_w + 1] = RED            # struck out
            pixelfont.draw_text(buf, LIST_X, y + 9, "NOT IN HARD MODE", RED_DK)
            self.hit.append(("level", i, 8, y - 3, LIST_X + name_w + 34, y + 16))
            return
        tag_x = LIST_X + name_w + 6
        tag_w = pixelfont.text_size("HARD")[0]
        if selected:
            self._highlight(buf, y, tag_x + tag_w + 18)
        pixelfont.draw_text(buf, LIST_X, y, name, AMBER_HI if selected else CREAM, outline=INK)
        pixelfont.draw_text(buf, tag_x, y, "HARD", RED, outline=INK)
        cleared = self.save.hard_cleared(lid)
        pixelfont.draw_text(buf, LIST_X, y + 9, "TRACE CHALLENGE", AMBER if selected else MUTED)
        if cleared:
            pixelfont.draw_bitmap(buf, tag_x + tag_w + 5, y, CHECK_ICON, {"#": GOOD})
        self.hit.append(("level", i, 8, y - 3, tag_x + tag_w + 18, y + 16))

    def _draw_level(self, buf, i, lid, name):
        y = LIST_Y + i * LIST_PITCH
        unlocked = self.save.is_unlocked(lid)
        done = self.save.is_complete(lid)
        selected = i == self.sel
        name_w = pixelfont.text_size(name)[0]
        if self.hard:
            self._draw_hard_level(buf, i, lid, name, y, selected, name_w)
            return

        if selected:                                   # highlight bar + pointer
            y0, y1 = y - 3, y + 16
            region = buf[y0:y1 + 1, 8:LIST_X + name_w + 34]
            region[:] = (region * 0.35 + np.array((38, 30, 78)) * 0.65).astype(np.uint8)
            buf[y0:y1 + 1, 8:10] = AMBER
            pixelfont.draw_text(buf, 13, y + 1, ">", AMBER_HI)   # pointer arrow

        if not unlocked:
            # locked levels are dim, but stay readable when highlighted
            name_color, score_color = ((150, 142, 190), (112, 104, 150)) if selected \
                else ((104, 96, 142), (78, 72, 108))
        elif selected:
            name_color, score_color = AMBER_HI, AMBER
        else:
            name_color, score_color = CREAM, MUTED
        pixelfont.draw_text(buf, LIST_X, y, name, name_color,
                            outline=INK if unlocked else None)
        score = "SCORE " + self.save.score_text(lid)
        pixelfont.draw_text(buf, LIST_X, y + 9, score, score_color)

        icon_x = LIST_X + name_w + 6
        if not unlocked:
            pixelfont.draw_bitmap(buf, icon_x, y, LOCK_ICON, {"#": DIM})
        elif done:
            pixelfont.draw_bitmap(buf, icon_x, y, CHECK_ICON, {"#": GOOD})

        self.hit.append(("level", i, 8, y - 3, LIST_X + name_w + 34, y + 16))

    def _draw_icons(self, buf):
        """Sound-effects and music toggles in the top-right corner."""
        W = self.sw
        for key, x, label in (("sfx", W - 39, "SOUND"), ("music", W - 21, "MUSIC")):
            on = self.save.setting(key)
            hot = self.hover_icon == key
            bx0, by0, bx1, by1 = draw_toggle(buf, x, 3, key, on, hot)
            self.hit.append(("icon", key, bx0, by0, bx1, by1))
            if hot:
                text = "%s %s" % (label, "ON" if on else "OFF")
                tw = pixelfont.text_size(text)[0]
                pixelfont.draw_text(buf, min(W - tw - 4, bx0), by1 + 4, text,
                                    AMBER_HI, outline=INK)

    # ------------------------------------------------------ level pop-up
    def _popup_rows(self):
        return SUBLEVELS[self.popup["lid"]]

    def _sub_state(self, sub):
        """locked / perfect / retry (done but not full marks, or failed) / open
        (hard mode: hard = not in hard mode, perfect = cleared, else open)"""
        if self.hard:
            if not sub.endswith("a"):
                return "hard"
            return "perfect" if self.save.hard_cleared(sub[:-1]) else "open"
        if not self.save.is_unlocked(sub):
            return "locked"
        if self.save.is_perfect(sub):
            return "perfect"
        if self.save.is_complete(sub) or self.save.is_failed(sub):
            return "retry"
        return "open"

    def _draw_popup(self, buf):
        """The two parts of a level (trace challenge + short response), in a
        small box over the dimmed menu."""
        p = self.popup
        rows = self._popup_rows()
        buf[:] = (buf * 0.3).astype(np.uint8)           # dim the menu behind
        name_w = max(pixelfont.text_size(n)[0] for _, n in rows)
        w = 8 + 10 + name_w + 8 + 9 + 8
        h = 8 + 9 + 9 + len(rows) * POPUP_ROW + 9 + 9 + 6
        x0 = (self.sw - w) // 2
        y0 = max(LIST_Y - 6, (self.sh - h) // 2)
        x1, y1 = x0 + w, y0 + h
        box(buf, x0 - 1, y0 - 1, x1 + 1, y1 + 1, INK)
        box(buf, x0, y0, x1, y1, AMBER)
        buf[y0 + 1, x0 + 1:x1] = AMBER_DK
        pixelfont.draw_text(buf, x0 + 8, y0 + 7, level_name(p["lid"]), AMBER_HI, outline=INK)
        buf[y0 + 19, x0 + 8:x1 - 7] = EDGE

        now = time.time()
        ix = x1 - 8 - 9                                  # icon column
        retry_rows = {}
        for i, (sub, name) in enumerate(rows):
            y = y0 + 26 + i * POPUP_ROW
            state = self._sub_state(sub)
            selected = p["sel"] == i
            if selected:
                region = buf[y - 3:y + 17, x0 + 3:ix - 3]
                region[:] = (region * 0.35 + np.array((38, 30, 78)) * 0.65).astype(np.uint8)
                buf[y - 3:y + 17, x0 + 3:x0 + 5] = AMBER
                pixelfont.draw_text(buf, x0 + 7, y + 1, ">", AMBER_HI)
            locked = state == "locked"
            if state == "hard":                       # hard mode: not playable, red
                nw = pixelfont.text_size(name)[0]
                pixelfont.draw_text(buf, x0 + 18, y, name, RED if selected else RED_DIM)
                buf[y + 3, x0 + 17:x0 + 19 + nw] = RED
                pixelfont.draw_text(buf, x0 + 18, y + 9, "NOT IN HARD MODE", RED_DK)
                self.hit.append(("p_sub", i, x0 + 3, y - 3, ix - 3, y + 16))
                continue
            name_color = ((150, 142, 190) if selected else (104, 96, 142)) if locked \
                else (AMBER_HI if selected else CREAM)
            pixelfont.draw_text(buf, x0 + 18, y, name, name_color,
                                outline=None if locked else INK)
            score = "SCORE " + self.save.score_text(sub)
            if self.hard:
                score = "HARD  1 ATTEMPT"
            if locked:
                score += "  LOCKED"
            elif self.save.is_failed(sub) and not self.hard:
                # failed on its own, but the level total still reaches 70%
                score += "  LEVEL PASSED" if self.save.made_up(p["lid"]) else "  FAILED"
            pixelfont.draw_text(buf, x0 + 18, y + 9, score,
                                (112, 104, 150) if locked else (AMBER if selected else MUTED))
            self.hit.append(("p_sub", i, x0 + 3, y - 3, ix - 3, y + 16))
            if locked:
                pixelfont.draw_bitmap(buf, ix + 2, y, LOCK_ICON, {"#": DIM})
            elif state == "perfect":
                pixelfont.draw_bitmap(buf, ix + 1, y, CHECK_ICON, {"#": GOOD})
                self.hit.append(("p_check", i, ix - 2, y - 2, ix + 10, y + 9))
            elif state == "retry":
                hot = self.hover_icon == ("retry", i)
                pixelfont.draw_bitmap(buf, ix, y, RETRY_ICON,
                                      {"#": (255, 150, 150) if hot else BAD})
                self.hit.append(("p_retry", i, ix - 2, y - 2, ix + 10, y + 9))
                retry_rows[i] = y

        # bottom: a short message line, then BACK
        my = y0 + 26 + len(rows) * POPUP_ROW
        if p["msg"] and now < p["msg_until"]:
            pixelfont.draw_text(buf, x0 + 8, my, p["msg"], AMBER_HI, outline=INK)
        by = my + 10
        hot = p["sel"] == len(rows) or self.hover_icon == "p_back"
        pixelfont.draw_text(buf, x0 + 8, by, "< BACK", AMBER_HI if hot else AMBER, outline=INK)
        bw = pixelfont.text_size("< BACK")[0]
        self.hit.append(("p_back", None, x0 + 5, by - 3, x0 + 10 + bw, by + 9))
        esc = "ESC TO CLOSE"
        pixelfont.draw_text(buf, x1 - 7 - pixelfont.text_size(esc)[0], by, esc, DIM)
        self.hit.append(("p_box", None, x0, y0, x1, y1))

        # "retry?" confirmation above the arrow that was clicked once
        i = p["confirm"]
        if i in retry_rows and now < p["confirm_until"]:
            lw = max(pixelfont.text_size(t)[0] for t in RETRY_CONFIRM)
            cx1 = min(self.sw - 2, ix + 12)
            cx0 = cx1 - lw - 7
            cy1 = retry_rows[i] - 4
            cy0 = cy1 - 9 * len(RETRY_CONFIRM) - 5
            box(buf, cx0, cy0, cx1, cy1, BAD, fill=(40, 10, 18))
            for k, line in enumerate(RETRY_CONFIRM):
                pixelfont.draw_text(buf, cx0 + 4, cy0 + 4 + 9 * k, line, (255, 190, 190))

    def open_popup(self, lid):
        rows = SUBLEVELS[lid]
        sel = 0
        for i, (sub, _) in enumerate(rows):          # first part still to do
            if self.hard:
                break
            if self.save.is_unlocked(sub) and not self.save.is_complete(sub):
                sel = i
                break
        self.popup = {"lid": lid, "sel": sel, "confirm": None, "confirm_until": 0.0,
                      "msg": "", "msg_until": 0.0}
        self.render()

    def close_popup(self):
        if self.popup is not None:
            self.popup = None
            self.hover_icon = None
            self.render()

    def open_dev_tools(self):
        from dev_tools import DevTools
        self.dev_tools = DevTools(self, self.app, on_close=self._dev_tools_closed)
        self.dev_tools.show()

    def _dev_tools_closed(self):
        self.dev_tools = None
        try:
            self.render()
        except tk.TclError:
            pass

    def on_escape(self):
        """ESC on the menu closes the developer tools or the level pop-up
        (called by retro_game.App)."""
        if getattr(self, "dev_tools", None) is not None:
            audio.play("click")
            self.dev_tools.close()
            return
        if self.popup is not None:
            audio.play("click")
            self.close_popup()

    def _popup_say(self, text, seconds=3.0):
        self.popup["msg"], self.popup["msg_until"] = text, time.time() + seconds
        self.render()
        self._after(int(seconds * 1000) + 50, self.render)

    def _popup_activate(self, i):
        rows = self._popup_rows()
        if i >= len(rows):
            audio.play("click")
            self.close_popup()
            return
        sub = rows[i][0]
        if self.hard:
            if self._sub_state(sub) == "hard":
                audio.play("wrong")
                self._popup_say("HARD MODE: TRACE CHALLENGES ONLY")
                return
            audio.play("click")
            self.app.open_hard(self.popup["lid"])
            return
        if not self.save.is_unlocked(sub):
            audio.play("wrong")
            self._popup_say("LOCKED: PASS %s FIRST" % rows[i - 1][1].split(" - ")[0])
            return
        if self.save.is_complete(sub, real=True) and not self.save.is_perfect(sub):
            # Replaying a passed part would only be practice (not recorded), so a
            # better score would be lost: treat it as a retry, with the same
            # "Retry level?" confirmation as the arrow.
            self._popup_retry(i)
            return
        audio.play("click")
        self.app.open_level(sub)

    def _popup_retry(self, i):
        p = self.popup
        sub = self._popup_rows()[i][0]
        if p["confirm"] == i and time.time() < p["confirm_until"]:
            audio.play("click")
            new_seed = self.save.retry(sub)
            self.app.open_level(sub, retry_seed=new_seed)
            return
        audio.play("click")
        p["confirm"], p["confirm_until"] = i, time.time() + 4.0
        self.render()
        self._after(4050, self.render)

    def render(self):
        buf = self._compose()
        self.photo = array_to_photo(buf, self.zoom)
        self.canvas.itemconfig(self.image_id, image=self.photo)

    # ----------------------------------------------------------------- events
    def _on_resize(self, event):
        # whole-number zoom so pixels stay square; the art itself is generated
        # large enough to fill the window
        self.zoom = max(1, min(event.width // MIN_W, event.height // MIN_H))
        self.sw = max(MIN_W, -(-event.width // self.zoom))      # round up: no gaps
        self.sh = max(MIN_H, -(-event.height // self.zoom))
        self.render()

    def _logical(self, event):
        return event.x // self.zoom, event.y // self.zoom

    def _find(self, event):
        lx, ly = self._logical(event)
        for kind, key, x0, y0, x1, y1 in self.hit:
            if self.popup is not None and not kind.startswith("p_"):
                continue                        # the pop-up covers the menu
            if x0 <= lx <= x1 and y0 <= ly <= y1:
                return kind, key
        return None, None

    def _set_hover(self, kind, key):
        if kind == "icon":
            icon = key
        elif kind == "p_retry":
            icon = ("retry", key)
        elif kind in ("new", "dev", "devtools", "p_back", "mode"):
            icon = kind
        else:
            icon = None
        changed = icon != self.hover_icon
        self.hover_icon = icon
        if kind == "level" and key != self.sel:
            self.sel = key
            changed = True
        if kind == "p_sub" and key != self.popup["sel"]:
            self.popup["sel"] = key
            changed = True
        clickable = kind and kind not in ("p_box", "p_check")
        self.canvas.config(cursor="hand2" if clickable else "arrow")
        if changed:
            self.render()

    def _on_motion(self, event):
        self._set_hover(*self._find(event))

    def _on_click(self, event):
        self.canvas.focus_set()
        kind, key = self._find(event)
        if self.popup is not None:
            if kind == "p_sub":
                self._popup_activate(key)
            elif kind == "p_retry":
                self._popup_retry(key)
            elif kind == "p_back" or kind is None:        # BACK, or a click outside
                audio.play("click")
                self.close_popup()
            return                                       # p_check / p_box: nothing
        if kind == "level":
            self.sel = key
            self._activate(key)
        elif kind == "icon":
            on = self.save.toggle_setting(key)
            if key == "music":
                audio.set_music(on)
            audio.play("click")             # silent when SOUND was just turned off
            self.render()
        elif kind == "dev":
            audio.play("click")
            on = self.save.toggle_dev_mode()
            self.say("DEVELOPER MODE ON: ALL LEVELS UNLOCKED" if on
                     else "DEVELOPER MODE OFF")
        elif kind == "devtools":
            audio.play("click")
            self.open_dev_tools()
        elif kind == "mode":
            audio.play("click")
            self.app.toggle_hard_mode()
        elif kind == "new":
            audio.play("click")
            if time.time() < self.confirm_until:
                self.app.start_new_game()
            else:
                self.confirm_until = time.time() + 3.5
                self.render()

    def _on_key(self, event):
        if self.popup is not None:
            n = len(self._popup_rows()) + 1             # the parts + BACK
            if event.keysym == "Up":
                self.popup["sel"] = (self.popup["sel"] - 1) % n
            elif event.keysym == "Down":
                self.popup["sel"] = (self.popup["sel"] + 1) % n
            else:
                self._popup_activate(self.popup["sel"])
                return
            self.render()
            return
        if event.keysym == "Up":
            self.sel = (self.sel - 1) % len(LEVELS)
        elif event.keysym == "Down":
            self.sel = (self.sel + 1) % len(LEVELS)
        else:
            self._activate(self.sel)
            return
        self.render()

    def _activate(self, index):
        lid, name = LEVELS[index]
        if self.hard and lid not in HARD_LEVELS:
            audio.play("wrong")
            self.say("HARD MODE: ONLY THE TRACE CHALLENGES OF LEVELS 1-3")
            return
        if not self.save.is_unlocked(lid):
            audio.play("wrong")
            self.say("LOCKED: PASS THE PREVIOUS LEVEL FIRST")
            return
        if lid in SUBLEVELS:                    # levels 1-3: choose part A or B
            audio.play("click")
            self.open_popup(lid)
            return
        audio.play("click")
        self.app.open_level(lid)

    @staticmethod
    def _wrap(text):
        """Split a message into lines no wider than MESSAGE_MAX_W. A "\\n" in
        the text always starts a new line."""
        lines = []
        for part in text.split("\n"):
            cur = ""
            for word in part.split():
                trial = (cur + " " + word).strip()
                if cur and pixelfont.text_size(trial)[0] > MESSAGE_MAX_W:
                    lines.append(cur)
                    cur = word
                else:
                    cur = trial
            if cur:
                lines.append(cur)
        return lines

    def say(self, text, seconds=2.5):
        """Show a short message under the level list. Hard mode shows none:
        its menu stays uncluttered (the specs box flashes after a reseed)."""
        if self.hard:
            return
        self.message, self.message_until = text, time.time() + seconds
        self.render()
        self._after(int(seconds * 1000) + 50, self.render)

    # ----------------------------------------------------------------- timers
    def _after(self, ms, fn):
        aid = self.after(ms, fn)
        self._after_ids.append(aid)

    def _blink(self):
        """Animation clock: the LED blinks every other step; the trophy's
        sparkles move every step."""
        self.frame += 1
        if self.frame % 2 == 0:
            self.led_on = not self.led_on
        if self.frame % 2 == 0 or self.save.has_trophy:
            self.render()
        self._blink_id = self.after(FRAME_MS, self._blink)

    def destroy(self):
        if self._blink_id is not None:
            try:
                self.after_cancel(self._blink_id)
            except tk.TclError:
                pass
        for aid in self._after_ids:
            try:
                self.after_cancel(aid)
            except tk.TclError:
                pass
        super().destroy()
