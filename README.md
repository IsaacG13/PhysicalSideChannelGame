# Side-Channel Attack!

A retro-style educational game about **physical side-channel attacks**. You play an
attacker who can't see a smart lock's secret key or code, only measure the device,
and you recover information about the key from how long it takes and how much
power it draws.

| Level | Topic | Status |
|---|---|---|
| Introduction | What side channels and leakage are (reading + true/false checks) | Playable |
| Level 1: Timing | Count the 1 bits of a square-and-multiply key from execution times | Playable |
| Level 2: SPA | Read all 16 key bits from one power trace | Playable |
| Level 3: SNR | Average noisy traces to raise the signal-to-noise ratio | Playable |
| Review | An overview page, then six true/false questions (Levels 1-3, one always on leakage models) | Playable |

## Quick start

You need **Python 3.9+** with **Tkinter**, plus the packages in
`sidechannel_game/requirements.txt` (NumPy, Matplotlib and pygame).

```bash
cd sidechannel_game
python -m pip install -r requirements.txt
python 576_PhysicalSideChannelAttackGame.py
```

On macOS and Linux use `python3` instead of `python`.

### Installing Python and Tkinter

- **Windows:** install Python from [python.org](https://www.python.org/downloads/). Keep
  "tcl/tk and IDLE" ticked and tick "Add python.exe to PATH".
- **macOS:** install Python from [python.org](https://www.python.org/downloads/).
  Homebrew Python also needs `brew install python-tk`.
- **Linux:** see [Linux: virtual environment](#linux-virtual-environment) below.

### Linux: virtual environment

On Linux the easiest way to run the game is a Python **virtual environment**: a
private folder (`sidechannel_game/.venv`) that holds the game's packages, so nothing
is installed system-wide and pip's "externally managed environment" error can't
happen.

1. Install Python, Tkinter and the venv module with your package manager. Tkinter
   can't come from pip, so it has to be installed this way:

   | Distribution | Command |
   |---|---|
   | Debian / Ubuntu / Mint | `sudo apt install python3 python3-tk python3-venv` |
   | Fedora | `sudo dnf install python3 python3-tkinter` |
   | Arch / Manjaro | `sudo pacman -S python tk` |

2. Create the environment and install the packages. You only need to do this once:

   ```bash
   cd sidechannel_game
   ./setup_venv.sh
   ```

   The script checks for Python 3.9+, Tkinter and the venv module, and says exactly
   what to install if one is missing. It then creates `.venv` and installs NumPy,
   Matplotlib and pygame into it. If pygame won't install, it tries `pygame-ce`
   instead. It is safe to run again. To use a particular Python, run
   `PYTHON=python3.12 ./setup_venv.sh`.

3. Start the game:

   ```bash
   ./run.sh
   ```

   `run.sh` takes the same options as `576_PhysicalSideChannelAttackGame.py`, for example `./run.sh --new`.

To do the same by hand:

```bash
cd sidechannel_game
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python 576_PhysicalSideChannelAttackGame.py
```

After `source .venv/bin/activate`, `python` and `pip` use the environment until
you type `deactivate` or close the terminal. To start over, delete the `.venv`
folder and run `./setup_venv.sh` again. The `.venv` folder is ignored by git.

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
- **Two parts per level:** Levels 1-3 are each split into two parts that are played
  and scored separately. Choosing a level on the main menu opens a small pop-up:
  - **Level XA - Trace challenge:** find the key (or, in Level 1, the number of 1
    bits). 3 / 2 / 1 points for attempt 1 / 2 / 3. Solving it on any attempt passes
    it and takes you straight to part B. Three wrong attempts fail it and give you a
    **new seed**, so the key can't be brute-forced by replaying.
  - **Level XB - Short response:** explain your reasoning in writing (7 points). It
    unlocks once part A is passed, and needs **70%** (5 of 7) to pass. A short
    response without full marks has a TRY AGAIN button (above FINISH LEVEL and
    above BACK TO MENU on the results screen): it erases that attempt and starts
    again with a different question.
- **How to play:** every trace challenge (Levels 1-3) opens with a step-by-step
  tour that highlights each panel; replay it with ? HOW TO PLAY. Hints sit under
  the submit box. Level 3 has 100 traces to acquire, in batches of up to 50.
- **Unlocking:** the next level unlocks when both parts are passed, or when part B
  was failed but the level total still reaches 70% (7 of 10), e.g. 3 + 4. Retrying
  part A for more points can therefore make up for a weak short response; the menu
  then shows part B as "LEVEL PASSED". The Introduction and the Review are single
  parts.
- **Retrying:** in the pop-up, a part that was passed without full marks, or failed,
  shows a red circular arrow. Click it once to see "Retry level? This will erase your
  previous attempt", and click it again to reset the part and start it. Retrying a
  trace challenge scrambles the seed; retrying a short response draws a different
  question. A part with full marks shows a green check mark instead: full marks are
  final. Clicking the name of a part without full marks asks for the same
  confirmation.
- **Reviewing:** a level or part with full marks opens READ-ONLY, so students can
  look back at their work: the solved trace challenge (its trace, the answer, SEE
  THE ANSWER), the short-answer question with their submitted answer and its marks,
  or the Review's questions with their answers. Nothing can be changed or recorded.
- **Replaying:** the Introduction can always be replayed (with full marks it is
  practice and nothing is recorded). A passed Introduction or Review without full
  marks can be replayed, and only a better score replaces the old one. The Review
  with full marks opens read-only.
- **Zoom (Levels 2 and 3):** 1x shows the whole trace, 2x a 2500 µs window, 3x
  1500 µs and 4x 750 µs. The < and > buttons jump a whole window, so the view always
  lines up with multiples of the window (at 3x: 0-1500, 1500-3000, ... µs). In the
  last window, a dashed line marked TRACE ENDS HERE shows where the trace stops.
- **Explanations:** after submitting a short response, SEE FULL EXPLANATION shows the
  question you answered and a model answer to that exact question (nothing about the
  trace challenge's answer, which is shown in part A with SEE THE ANSWER).
- **Scoring:**
  - Introduction: 2.5 points per true/false question (4 questions, 10 in total, 3 of 4 to pass).
  - Levels 1-3: 3 for the trace challenge + 7 for the short response (10 in total).
  - Review: 1 point for each of the two Level 1 true/false questions and 2 points for
    each of the four Level 2 / 3 questions (10 in total, 7 to pass).
- **Question pools:** questions are drawn at random, and never the same one twice in
  a row:
  - Levels 1-3: one short-answer question from a pool of 5 per level. The question
    stays the same if you leave and come back, until you submit. Two of the five in
    each level ask about the leakage model (Level 1: the timing model, time grows
    with the key's Hamming weight; Levels 2-3: block height follows the Hamming
    weight of the data).
  - Introduction: each of the 4 true/false pages draws from a pool of 4 (16 in total).
  - Review: each of the 6 true/false pages draws from a pool of 4 (24 in total).
    Questions 1-2 are about Level 1, 3 about Level 2, 4 about leakage models (every
    question in that pool is, so each run asks one) and 5-6 about Level 3.
- **Finishing:** when every level is passed, the padlock on the main menu opens and
  its blinking LED turns from red to green. Passing the Review then shows a
  congratulations screen with the score of every level:
  - all levels with full marks: congratulations on a perfect run;
  - otherwise: congratulations, and a challenge to score perfect on every level,
    with a hint that a perfected save unlocks a special challenge. If a later
    retry completes the perfect run, the perfect-run screen is shown once when you
    return to the menu.
  A jingle plays on arrival (one for a perfect run, another otherwise). Failing the
  Review shows "SCORE HIGHER ON REVIEW TO FINISH THE GAME!". A real attempt at the
  Review has no MENU button: once started it must be finished.
- **Hard mode:** the perfect-run screen has an UNLOCK HARD MODE panel beside it.
  It switches the main menu to hard mode: the title reads "SIDE-CHANNEL ATTACK! -
  HARD" in red, the lamp glows red, the padlock is locked again, and Levels 1-3 say
  HARD. A HARD MODE / NORMAL MODE button next to NEW GAME switches between the two
  menus; hard mode never touches normal progress, and it has its own music.
  - Only the trace challenges of Levels 1-3 can be played. The Introduction, the
    short responses and the Review are marked out in red.
  - The device specs are seeded: S is 132-156 µs and M is 1.23-1.45 × S. They are
    shown only on the menu (DEVICE SPECS, above the board), so note them down. The
    hard-mode menu shows no pop-up messages.
  - Every hard level has a clock (Level 1: 10 seconds, Level 2: 45 seconds, Level 3:
    1 minute, ticking every second), one attempt,
    no hints, no mission briefing, device specs or objective, 20% more noise and
    crimson colours. Level 1 hides the run statistics and allows 5 batches of 20
    runs; Levels 2 and 3 have no zoom; Level 3 acquires 10 traces at a time up to
    60, always shows the latest single trace and can't clear the average.
  - A wrong answer, running out of time or leaving early
    fails the level and reseeds hard mode: new S, M and keys. The menu's specs box
    flashes with the new values.
  - Clearing all three hard levels opens a trophy screen (both victory tunes play
    together). Its only button, TAKE THE TROPHY, returns to the menu, where a
    sparkling trophy now sits on the table, in both modes. After that, NEW GAME (a
    manual re-seed) keeps every level open and all progress. The NEW GAME screen's RESET COMPLETELY option erases everything,
    hard mode and trophy included.
- **Sound:** the SOUND and MUSIC icons in the top-right of the main menu switch the
  effects and the background music on and off. Inside a level, press **Esc** to open
  the audio menu with the same two switches. Press Esc again (or RESUME) to close it.
  A tip at the bottom of the Introduction's first page says so.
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

If that folder can't be written, the game saves `save.json` in the
`sidechannel_game` folder.
Delete the file to reset everything.

## Project layout

```text
PhysicalSideChannelGame/
├── README.md
└── sidechannel_game/
    ├── 576_PhysicalSideChannelAttackGame.py   START HERE
    ├── requirements.txt     NumPy, Matplotlib, pygame
    ├── setup_venv.sh        Linux / macOS: create the virtual environment
    ├── run.sh               ... and start the game with it
    ├── content/             text, questions and numbers (the files to edit)
    ├── screens/             one file per screen
    ├── engine/              simulation, scoring, saving, sound, pixel art
    ├── assets/sounds/       music and sound effects
    └── tests/               selftest.py and the grader's example answers
```

**`content/`: what a teacher would edit**

| File | What it holds |
|---|---|
| `intro_content.py` | Introduction pages, figures and their true/false pools |
| `review_content.py` | Review overview page and its six true/false pools |
| `question_pools.py` | Short-response questions, rubrics, model answers and sample answers (Levels 1-3) |
| `power_rules.py` | Levels 2 and 3: names, briefings, hints and the original short-answer rubric |
| `config.py` | Tunable numbers: key, timing jitter, batch sizes, attempts, power-trace model |

**`screens/`: what the player sees**

| File | Screen |
|---|---|
| `screen_menu.py`, `screen_seed.py` | Main menu and NEW GAME (seed) screen |
| `screen_intro.py` | Introduction (reading pages, figures, true/false checks) |
| `screen_review.py` | Review level (reuses the introduction screen) |
| `screen_level1.py` | Level 1 (timing): part A (lab) and part B (short response) |
| `screen_power.py` | Levels 2 and 3: parts A and B |
| `screen_hard.py` | Hard mode: the three trace challenges against the clock |
| `screen_congrats.py` | Congratulations (perfect run or challenge), the way into hard mode, and the trophy screen |
| `tour.py` | The HOW TO PLAY tour shared by the Level 1-3 trace challenges |
| `audio_menu.py` | The Esc audio menu shown inside levels |

**`engine/`: how it works underneath**

| File | What it does |
|---|---|
| `timing_rules.py` | Level 1 timing simulation, hints and short-answer grading |
| `sim.py` | Power-trace model for Levels 2 and 3 |
| `progress.py` | Save file, scores, pass mark, unlocking, hard mode |
| `audio.py` | Sound effects and music |
| `retro.py`, `pixelfont.py`, `scene_art.py` | Colours, fonts, widgets and pixel art |

`576_PhysicalSideChannelAttackGame.py` adds the three code folders to Python's import path, so the files
import each other by name as before.

### Tuning the difficulty

Change the numbers in `content/config.py` (for example `L1_JITTER_SIGMA_IN_TM`, the timing
jitter in multiples of one multiply time), then run:

```bash
python tests/selftest.py
```

It simulates many students with the same simulator the game uses and prints how
often the correct answer comes out for different amounts of data. It also checks the
question pools: every short-answer question needs a full-marks sample answer in
`question_pools.SAMPLES`, every true/false page needs 4 questions, each level needs 2-3
leakage-model questions, and one Review page must be all about leakage models.

### How short responses are graded

Each question has three rubric points (3 + 2 + 2). A point is awarded when the answer
mentions the right ideas, such as "multiply" and "1 bit", in one sentence or spread
over up to three sentences next to each other. Each idea accepts many wordings, for
example "multiplication", "an extra block", "1's" or "ones", and common misspellings
such as "multipy" or "averge" are forgiven. Keyword lists and fragments of fewer than
three words don't count.

`tests/selftest.py` also grades the example answers in `grading_examples.py`:
- every correct answer must get full marks
- every answer with a mistake must miss at least one point
- junk answers must score 0

If students write a correct answer that loses points, add it to `CORRECT` in
`tests/grading_examples.py`, widen the matching pattern in
`content/question_pools.py`, and run `python tests/selftest.py` again.

## Credits

Background music: "Swing Jazz Study Session" by Alex Morgan. Sound effects are from
royalty-free libraries; check each file's licence before publishing the game. The
hard-mode music (`hard_music.mp3`), clock tick and the two win jingles
(`win_perfect.mp3`, `win_passed.mp3`) were added with hard mode; check their
licences too.
