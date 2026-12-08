# Side-Channel Attack!

A retro-style educational game about **physical side-channel attacks**. You play an
attacker who can't see a smart lock's secret key or code, only measure the device,
and you recover information about the key from how long it takes and how much
power it draws.

| Level | Topic | Status |
|---|---|---|
| Introduction | What side channels and leakage are (reading + true/false checks) | Playable |
| Level 1: Timing | Count the 1 bits of a square-and-multiply key from execution times | Playable |
| Level 2: SPA | Read all 16 key bits from one power trace | Prototype (playable, in development) |
| Level 3: SPA Advanced | Average noisy traces; compare with a protected lock | Prototype (playable, in development) |
| Review | Recap of Levels 1-3 and six true/false questions (two per level) | Playable |

## Quick start

You need **Python 3.9+** with **Tkinter**, plus the packages in
`sidechannel_game/requirements.txt` (NumPy, Matplotlib and pygame).

```bash
cd sidechannel_game
python -m pip install -r requirements.txt
python retro_game.py
```

On macOS and Linux use `python3` instead of `python`.

### Installing Python and Tkinter

- **Windows:** install Python from [python.org](https://www.python.org/downloads/). Keep
  "tcl/tk and IDLE" ticked and tick "Add python.exe to PATH".
- **macOS:** install Python from [python.org](https://www.python.org/downloads/).
  Homebrew Python also needs `brew install python-tk`.
- **Linux:** install Tkinter with your package manager first:
  - Debian/Ubuntu: `sudo apt install python3-tk python3-pip`
  - Fedora: `sudo dnf install python3-tkinter python3-pip`
  - Arch: `sudo pacman -S tk python-pip`

  If pip refuses with "externally managed environment", use a virtual environment:

  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt
  ```

pygame is only used for sound. Without it (or without a sound device) the game
runs silently, and the terminal shows a line starting with `[audio] Sound is OFF`
that says why. If pygame is missing, install it for the same Python that runs the
game (the message prints the exact command). If `pip install pygame` fails on a very
new Python version, try `pip install pygame-ce` instead; the game works with either.

The screen is designed for 1366×768 or larger; high-DPI displays are scaled
automatically.

## How the game works

- **Seed:** the first launch asks for a seed (type one or press RANDOMIZE). The seed
  decides the lock's secret key, so the same seed always gives the same game.
- **Unlocking:** each level unlocks when the level above it is **passed**.
- **Scoring:** a level is passed with **70% or more** of its points.
  - Introduction: 5 points per true/false question (10 in total).
  - Levels 1-3: 3 / 2 / 1 points for the answer (attempt 1 / 2 / 3) plus 7 points
    for the written explanation (10 in total).
  - Review: 5 points per true/false question (30 in total, so 5 of 6 must be right).
- **Question pools:** questions are drawn at random, and never the same one twice in
  a row:
  - Levels 1-3: one short-answer question from a pool of 5 per level. The question
    stays the same if you leave and come back, until you submit.
  - Introduction: each of the 2 true/false pages draws from a pool of 4 (8 in total).
  - Review: each of the 6 true/false pages draws from a pool of 4 (24 in total).
    Questions 1-2 are about Level 1, 3-4 about Level 2 and 5-6 about Level 3.
- **Finishing:** when every level is passed, the padlock on the main menu opens and
  its blinking LED turns from red to green.
- **Failing:** below 70% the level must be played again. Failing a level that uses
  the seed's data (Level 1 onwards) also gives you a **new seed**, so the key can't
  be brute-forced by replaying.
- **Sound:** the SOUND and MUSIC icons in the top-right of the main menu switch the
  effects and the background music on and off. Inside a level, press **Esc** to open
  the audio menu with the same two switches. Press Esc again (or RESUME) to close it.
- **Developer mode (temporary):** the DEV MODE button on the main menu unlocks every
  level for testing. It does not count as passing them, so the lock stays shut. It
  will be removed later.
- **Saving:** progress, scores and the seed are saved automatically.

### Command-line options

```text
--seed TEXT   start a new game with that seed (the same seed keeps progress)
--new         show the NEW GAME screen
--save PATH   use another save file (handy for demos and testing)
```

### Save file

| OS | Location |
|---|---|
| Windows | `%APPDATA%\SideChannelGame\save.json` |
| macOS | `~/Library/Application Support/SideChannelGame/save.json` |
| Linux | `~/.local/share/SideChannelGame/save.json` |

If that folder can't be written, the game saves `save.json` next to the code.
Delete the file to reset everything.

## Project layout

All code lives in `sidechannel_game/`:

| File | What it does |
|---|---|
| `retro_game.py` | **Start here.** Window and moving between screens |
| `screen_menu.py`, `screen_seed.py` | Main menu and NEW GAME (seed) screen |
| `screen_intro.py`, `intro_content.py` | Introduction screens; the text and true/false pools live in `intro_content.py` |
| `screen_review.py`, `review_content.py` | Review level (reuses the introduction screen); text and true/false pools in `review_content.py` |
| `question_pools.py` | Short-answer question pools of Levels 1-3, with their rubrics |
| `audio_menu.py` | The Esc audio menu shown inside levels |
| `screen_level1.py` | Level 1 (timing attack) screens |
| `game_with_hints.py` | Level 1 simulation, hints and short-answer scoring |
| `screen_power.py`, `power_rules.py` | Levels 2 and 3 (prototypes): screens, and their text, hints and rubric |
| `config.py` | Tunable numbers: key, timing jitter, batch sizes, attempts, power-trace model |
| `sim.py` | Power-trace model for Levels 2 and 3 |
| `progress.py` | Save file, scores, pass mark, unlocking |
| `audio.py`, `assets/sounds/` | Sound effects and background music |
| `retro.py`, `pixelfont.py`, `scene_art.py` | Colours, fonts, widgets and pixel art |
| `selftest.py` | Headless difficulty check (see below) |

### Tuning the difficulty

Change the numbers in `config.py` (for example `L1_JITTER_SIGMA_IN_TM`, the timing
jitter in multiples of one multiply time), then run:

```bash
python selftest.py
```

It simulates many students with the same simulator the game uses and prints how
often the correct answer comes out for different amounts of data. It also checks the
question pools: every short-answer question needs a full-marks sample answer in
`question_pools.SAMPLES`, and every true/false page needs 4 questions.

## Credits

Background music: "Swing Jazz Study Session" by Alex Morgan. Sound effects are from
royalty-free libraries; check each file's licence before publishing the game.
