"""
retro_game.py -- START THE GAME HERE:   python retro_game.py

Flow:  (first launch) NEW GAME screen -> main menu -> levels.
       (later launches) main menu straight away, with your saved seed and
       progress. NEW GAME (bottom-left of the menu) starts over.

Command-line options (all optional)
    --seed TEXT    start a new game with this seed (skips the seed screen).
                   If the saved game already uses this seed, progress is kept.
    --new          ignore the saved game and show the NEW GAME screen
    --save PATH    use a different save file (handy for testing / demos)

Files
    retro_game.py     this file: window + moving between screens
    screen_menu.py    main menu          screen_seed.py   seed entry
    screen_intro.py   introduction       screen_level1.py Level 1 (timing)
    screen_power.py   Levels 2 and 3 (power traces; rules in power_rules.py)
    intro_content.py  the text of the introduction (easy to edit)
    game_with_hints.py  Level 1 simulation, hints and scoring (reused as-is)
    retro.py          colours, fonts, widgets      pixelfont.py, scene_art.py  pixel art
    audio.py          sound effects + music (assets/sounds/)
    audio_menu.py     the ESC pause / audio menu shown inside levels
    question_pools.py the short-answer questions of Levels 1-3 (random pick)
    screen_review.py, review_content.py   the Review level
    screen_congrats.py  congratulations (and the way into hard mode)
    screen_hard.py    HARD MODE: the trace challenges against the clock
    progress.py       save file
"""

import argparse
import tkinter as tk

import audio
import retro
from progress import SaveData, clean_seed
from retro import C


class App:
    def __init__(self, root, save, seed=None, force_new=False):
        self.root = root
        self.save = save
        self.fonts = retro.make_fonts(root)
        self.screen = None
        self.level_id = None               # id of the level on screen (None = menu etc.)
        self.audio_menu = None             # the ESC overlay while it is open

        root.title("Side-Channel Attack!")
        root.configure(bg=C["bg"])
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        w, h = min(retro.px(1200), sw - 40), min(retro.px(760), sh - 90)
        root.geometry("%dx%d+%d+%d" % (w, h, max(0, (sw - w) // 2), max(0, (sh - h) // 3)))
        root.minsize(min(retro.px(1100), w), min(retro.px(680), h))

        audio.init(root, save)             # sound effects + background music

        self.container = tk.Frame(root, bg=C["bg"])
        self.container.pack(fill="both", expand=True)
        root.bind("<Escape>", self._on_escape)

        seed = clean_seed(seed) if seed else ""
        if seed and seed != self.save.seed:
            self.save.new_game(seed)           # a different seed means a new game
        if force_new and not seed:
            self.show_seed(first_time=not self.save.has_game)
        elif self.save.has_game:
            self.show_menu()
        else:
            self.show_seed(first_time=True)

    # -------------------------------------------------------------- switching
    def _swap(self, make_screen, track=None):
        self.close_audio_menu()
        self.level_id = None
        if self.screen is not None:
            self.screen.destroy()
        # hard mode has its own music
        audio.set_track(track or ("hard" if self.save.hard_active else "normal"))
        self.screen = make_screen(self.container)
        self.screen.pack(fill="both", expand=True)

    # ------------------------------------------------------------ ESC menu
    def _on_escape(self, event=None):
        """ESC: close the audio menu, else close a level's pop-up, else (only
        inside a level) open the audio menu."""
        if self.audio_menu is not None:
            self.close_audio_menu()
            return
        if self.level_id is None:
            handler = getattr(self.screen, "on_escape", None)   # e.g. the menu's pop-up
            if handler is not None:
                handler()
            return
        close_popup = getattr(self.screen, "_modal_close", None)
        if close_popup is not None:
            close_popup()
            return
        self.open_audio_menu()

    def open_audio_menu(self):
        from audio_menu import AudioMenu
        if self.audio_menu is None:
            self.audio_menu = AudioMenu(self.container, self, on_close=self._menu_closed)
            self.audio_menu.show()

    def close_audio_menu(self):
        if self.audio_menu is not None:
            self.audio_menu.close()

    def _menu_closed(self):
        self.audio_menu = None

    @property
    def paused(self):
        """True while the audio menu covers the level (screens ignore keys)."""
        return self.audio_menu is not None

    # -------------------------------------------------------------- screens
    def show_menu(self, message=None, seconds=3.5):
        if self.save.flag("trophy_pending"):
            self.show_trophy()                # the last hard level was just cleared
            return
        if (not self.save.flag("congrats_perfect") and not self.save.dev_mode
                and not self.save.hard_active and self.save.all_perfect(real=True)):
            self.show_congrats()          # a retry just completed the perfect run
            return
        if not self.save.hard_unlocked and self.save.all_perfect(real=True):
            # A perfect game earns hard mode however the congratulations screen
            # was left (or skipped): the menu then shows the HARD MODE toggle.
            self.save.hard["unlocked"] = True
            self.save.hard_seed
            self.save.hard.setdefault("levels", {})
            self.save.save()
        from screen_menu import MenuScreen
        self._swap(lambda parent: MenuScreen(parent, self))
        if message:
            screen = self.screen
            self.root.after(150, lambda: screen.winfo_exists() and screen.say(message, seconds))

    def show_congrats(self):
        """After the Review once every level is passed (screen_congrats.py)."""
        from screen_congrats import CongratsScreen
        if self.save.all_perfect(real=True):
            self.save.set_flag("congrats_perfect")
        self._swap(lambda parent: CongratsScreen(parent, self), track="normal")

    def show_trophy(self):
        """After clearing every hard level (screen_congrats.TrophyScreen)."""
        from screen_congrats import TrophyScreen
        self._swap(lambda parent: TrophyScreen(parent, self))

    def enter_hard_mode(self):
        """The congratulations screen's UNLOCK HARD MODE button."""
        self.save.unlock_hard()
        self.show_menu()

    def toggle_hard_mode(self):
        """The menu's HARD MODE / NORMAL MODE button."""
        on = not self.save.hard_active
        self.save.set_hard_active(on)
        self.show_menu(message=None if on else "NORMAL MODE", seconds=4)

    def open_hard(self, level_id):
        """A hard-mode trace challenge ("level1" / "level2" / "level3")."""
        from screen_hard import SCREENS
        self._swap(lambda parent: SCREENS[level_id](parent, self), track="hard")
        self.level_id = "hard_" + level_id

    def fail_message(self, level_id, new_seed=None):
        """Menu message after a failed level (shown instead of 'UNLOCKED!')."""
        from progress import level_name
        goal = "FINISH THE GAME" if level_id == "review" else "PROCEED"
        text = "SCORE HIGHER ON %s TO %s!\n" % (level_name(level_id), goal)
        if new_seed:
            text += "YOUR TAMPERING HAS CAUSED THE SEED TO SCRAMBLE!."
        return text

    def show_seed(self, first_time):
        from screen_seed import SeedScreen
        self._swap(lambda parent: SeedScreen(parent, self, first_time))

    def start_new_game(self):
        """Called by the menu after the player confirms."""
        self.show_seed(first_time=False)

    def begin_game(self, seed, everything=False):
        """Called by the seed screen: save the seed, wipe progress, go to menu.
        everything=True (RESET COMPLETELY) also erases hard mode and the trophy."""
        self.save.new_game(seed, everything=everything)
        self.show_menu()

    def open_level(self, level_id, retry_seed=None):
        """Open a level, or one part of Levels 1-3 ("level1a" = trace
        challenge, "level1b" = short response). retry_seed: the new seed after
        a retry from the menu (shown in the level)."""
        if level_id == "intro":
            from screen_intro import IntroScreen
            self._swap(lambda parent: IntroScreen(parent, self))
        elif level_id in ("level1a", "level1b"):
            from screen_level1 import Level1Screen
            self._swap(lambda parent: Level1Screen(parent, self, part=level_id[-1]))
        elif level_id in ("level2a", "level2b"):
            from screen_power import Level2Screen
            self._swap(lambda parent: Level2Screen(parent, self, part=level_id[-1]))
        elif level_id in ("level3a", "level3b"):
            from screen_power import Level3Screen
            self._swap(lambda parent: Level3Screen(parent, self, part=level_id[-1]))
        elif level_id == "review":
            from screen_review import ReviewScreen
            self._swap(lambda parent: ReviewScreen(parent, self))
        else:                                   # levels not built yet
            if hasattr(self.screen, "say"):
                self.screen.say("COMING SOON")
            return
        self.level_id = level_id
        if retry_seed and hasattr(self.screen, "feedback"):
            self.screen.feedback.config(
                fg=C["warn"], text="Retry: new seed %s." % retry_seed)


def main():
    parser = argparse.ArgumentParser(description="Side-Channel Attack! (retro build)")
    parser.add_argument("--seed", help="start a new game with this seed")
    parser.add_argument("--new", action="store_true", help="show the NEW GAME screen")
    parser.add_argument("--save", help="path of the save file to use")
    args = parser.parse_args()

    retro.enable_hidpi()
    retro.apply_matplotlib_style()
    root = tk.Tk()
    App(root, SaveData(args.save), seed=args.seed, force_new=args.new)
    root.mainloop()
    audio.shutdown()


if __name__ == "__main__":
    main()
