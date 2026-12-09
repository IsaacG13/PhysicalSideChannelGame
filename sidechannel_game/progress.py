"""
progress.py -- saving the player's seed, level progress and settings.

One save slot per computer user. The file is plain JSON so you can open it,
read it, or delete it to reset the game.

Where the file lives
    Windows : %APPDATA%\\SideChannelGame\\save.json
    macOS   : ~/Library/Application Support/SideChannelGame/save.json
    Linux   : ~/.local/share/SideChannelGame/save.json   (or $XDG_DATA_HOME)
If that folder cannot be written, the game falls back to a save.json next to
the program. Use  --save PATH  on the command line to choose another file.

What is stored
    seed       the player's seed (text exactly as entered / generated)
    levels     per level: whether it was completed (= passed) plus score details.
               A failed level keeps only {failed, score, max_score, fails}.
               Levels 1-3 are stored as two SUB-LEVELS each (see SUBLEVELS):
               "level1a" (trace challenge) and "level1b" (short response).
    settings   sound-effects / music on-off, developer mode
    flags      small "have we shown this once" markers (e.g. the Level 1 tour)
               plus which pool questions were asked last (see pick_question)
    hard       HARD MODE (unlocked by a perfect game): whether it is unlocked
               and showing, its own seed (which decides the device specs S
               and M and the keys), which hard levels were cleared, and the
               trophy. It survives NEW GAME; only a complete reset erases it.
"""

import hashlib

import json
import os
import random
import sys
import tempfile

SAVE_VERSION = 1

# Order matters: each level unlocks when the one before it is completed.
# (id, name shown in the menu)
LEVELS = [
    ("intro", "INTRODUCTION"),
    ("level1", "LEVEL 1: TIMING"),
    ("level2", "LEVEL 2: SPA"),
    ("level3", "LEVEL 3: SPA ADVANCED"),
    ("review", "REVIEW"),
]
LEVEL_IDS = [lid for lid, _ in LEVELS]

# Levels 1-3 are split into two parts that are played and scored separately:
#   A  trace challenge  (find the key / bit count)   3 / 2 / 1 points
#   B  short response   (explain it in writing)      7 points
# B unlocks once A is passed; the next level unlocks once A and B are passed.
SUBLEVELS = {
    "level1": [("level1a", "LEVEL 1A - TRACE CHALLENGE"), ("level1b", "LEVEL 1B - SHORT RESPONSE")],
    "level2": [("level2a", "LEVEL 2A - TRACE CHALLENGE"), ("level2b", "LEVEL 2B - SHORT RESPONSE")],
    "level3": [("level3a", "LEVEL 3A - TRACE CHALLENGE"), ("level3b", "LEVEL 3B - SHORT RESPONSE")],
}
PARENT = {sub: lid for lid, subs in SUBLEVELS.items() for sub, _ in subs}
TRACE_PARTS = tuple(subs[0][0] for subs in SUBLEVELS.values())     # level1a, ...

# Scores shown in the menu. TINKER: set SHOW_REAL_SCORES = False to go back to
# the "0/0" placeholder everywhere.
SHOW_REAL_SCORES = True
PLACEHOLDER_SCORE = "0/0"          # levels with no scoring yet
MAX_SCORES = {"intro": 10, "review": 10,
              "level1a": 3, "level1b": 7, "level2a": 3, "level2b": 7,
              "level3a": 3, "level3b": 7}
for _lid, _subs in SUBLEVELS.items():                     # a level = the sum of its parts
    MAX_SCORES[_lid] = sum(MAX_SCORES[sub] for sub, _ in _subs)

# A level is passed with at least this share of its points; below it the level
# is failed, stays incomplete, and must be played again before the next unlocks.
# Exception: a TRACE CHALLENGE is passed with any points at all (solved on
# attempt 1, 2 or 3); it fails only when all 3 attempts are wrong.
PASS_FRACTION = 0.70

# Levels whose data comes from the seed. Failing one of these gives the player a
# NEW random seed (new key), so a level can't be brute-forced by replaying it.
SEEDED_LEVELS = TRACE_PARTS


# Hard mode: only the three trace challenges, one attempt, against the clock.
# The device specs come from the hard seed: S takes HARD_S_RANGE µs and M is
# HARD_RATIO_RANGE times S. Noise is HARD_NOISE times the normal level.
HARD_LEVELS = ("level1", "level2", "level3")
HARD_S_RANGE = (132, 156)            # µs, whole numbers
HARD_RATIO_RANGE = (1.23, 1.45)      # M = ratio x S, two decimals
HARD_NOISE = 1.2                     # +20% noise on every level
HARD_SECONDS = {"level1": 10, "level2": 60, "level3": 90}   # each hard level's clock


def hard_specs(seed):
    """(S in µs, M / S ratio) for a hard-mode seed."""
    digest = hashlib.sha256(("hard-specs|%s" % seed).encode("utf-8")).digest()
    rng = random.Random(int.from_bytes(digest[:8], "big"))
    t_s = rng.randint(*HARD_S_RANGE)
    ratio = round(rng.uniform(*HARD_RATIO_RANGE), 2)
    return t_s, ratio


def level_name(level_id):
    names = dict(LEVELS)
    for subs in SUBLEVELS.values():
        names.update(subs)
    return names.get(level_id, level_id.upper())


def fmt_points(x):
    """7 -> "7", 7.5 -> "7.5" (Introduction questions are worth 2.5)."""
    x = round(float(x), 2)
    return str(int(x)) if x == int(x) else ("%.2f" % x).rstrip("0")


def passed(score, max_score, level_id=None):
    """True if score is at least PASS_FRACTION of max_score (any points at all
    for a trace challenge)."""
    if level_id in TRACE_PARTS:
        return score > 0
    return max_score > 0 and score >= PASS_FRACTION * max_score - 1e-9


def default_save_path():
    """Per-user save location, different on each operating system."""
    home = os.path.expanduser("~")
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
    elif sys.platform == "darwin":
        base = os.path.join(home, "Library", "Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    return os.path.join(base, "SideChannelGame", "save.json")


def fallback_save_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "save.json")


def random_seed():
    """A fresh random 8-digit seed, as text."""
    return str(random.SystemRandom().randrange(10_000_000, 100_000_000))


def clean_seed(text):
    """Normalise what the player typed. Returns '' if nothing usable."""
    return " ".join(str(text).split())[:24]


def _blank():
    return {
        "version": SAVE_VERSION,
        "seed": None,
        "levels": {},
        "settings": {"sfx": True, "music": True},
        "flags": {},
    }


class SaveData:
    """Loads, edits and writes the save file."""

    def __init__(self, path=None):
        self.path = path or default_save_path()
        self.data = _blank()
        self.load()

    # ------------------------------------------------------------ file access
    def load(self):
        """Read the first save file that exists (default location, then the
        fallback next to the program). A corrupt file is kept as .bak."""
        for candidate in dict.fromkeys([self.path, fallback_save_path()]):
            if not os.path.exists(candidate):
                continue
            try:
                with open(candidate, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if not isinstance(loaded, dict):
                    raise ValueError("save file is not a JSON object")
            except (OSError, ValueError):
                try:
                    os.replace(candidate, candidate + ".bak")
                except OSError:
                    pass
                continue
            merged = _blank()
            merged.update(loaded)
            merged["settings"] = {**_blank()["settings"], **loaded.get("settings", {})}
            self.path = candidate
            self.data = merged
            self._migrate()
            return

    def _migrate(self):
        """Saves from before the A / B split stored "level1" etc. as one record:
        turn a completed one into its two parts, drop an unfinished one."""
        levels = self.data["levels"]
        for lid, subs in SUBLEVELS.items():
            old = levels.pop(lid, None)
            if not old or not old.get("completed"):
                continue
            (a, _), (b, _) = subs
            levels.setdefault(a, {"completed": True, "score": int(old.get("bit_points", 0)),
                                  "max_score": MAX_SCORES[a]})
            levels.setdefault(b, {"completed": True, "score": int(old.get("sa_points", 0)),
                                  "max_score": MAX_SCORES[b]})
        # The Review used to be out of 30 (5 per question); it is now out of 10.
        rev = levels.get("review")
        if rev and rev.get("max_score") == 30:
            rev["score"] = int(round(rev.get("score", 0) * 10 / 30.0))
            rev["max_score"] = 10

    def save(self):
        """Write atomically so a crash mid-write cannot corrupt the save."""
        for path in (self.path, fallback_save_path()):
            try:
                folder = os.path.dirname(path)
                os.makedirs(folder, exist_ok=True)
                fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(self.data, f, indent=2)
                os.replace(tmp, path)
                self.path = path
                return True
            except OSError:
                continue
        return False  # saving is best-effort: the game keeps running

    # ------------------------------------------------------------------- seed
    @property
    def seed(self):
        return self.data.get("seed")

    @property
    def has_game(self):
        return bool(self.data.get("seed"))

    def new_game(self, seed, everything=False):
        """Start over with a new seed: progress is wiped, settings are kept.
        Hard mode (and the trophy) is kept too, unless everything=True: the
        seed screen's RESET COMPLETELY option. With the trophy, a re-seed keeps
        all progress as well (finished levels remember the seed they were
        played with, so their read-only review still matches)."""
        old = self.data
        settings = old.get("settings", _blank()["settings"])
        hard = old.get("hard")
        self.data = _blank()
        self.data["settings"] = settings
        if hard and not everything:
            self.data["hard"] = hard
            if hard.get("trophy"):
                for key in ("levels", "flags"):
                    if key in old:
                        self.data[key] = old[key]
                for rec in self.data["levels"].values():
                    if old.get("seed"):
                        rec.setdefault("seed", old["seed"])
        self.data["seed"] = clean_seed(seed)
        self.save()

    # --------------------------------------------------------------- progress
    def level(self, level_id):
        """The stored record for a level (a dict; empty if never played)."""
        return self.data["levels"].setdefault(level_id, {})

    def is_complete(self, level_id, real=False):
        """Passed? A level with parts is complete when every part is.
        In developer mode every level counts as complete (with full points)
        unless real=True, which looks only at what was actually played."""
        if level_id in SUBLEVELS:
            if all(self.is_complete(sub, real) for sub, _ in SUBLEVELS[level_id]):
                return True
            return self.made_up(level_id, real)
        if bool(self.data["levels"].get(level_id, {}).get("completed")):
            return True
        return self.dev_mode and not real

    def made_up(self, level_id, real=False):
        """A level whose short response was failed, but whose trace challenge
        was passed with enough points that the level total still reaches 70%
        (e.g. 3 + 4 = 7 of 10). Such a level counts as passed."""
        if level_id not in SUBLEVELS:
            return False
        (a, _), (b, _) = SUBLEVELS[level_id]
        if not self.is_complete(a, real) or self.result(b, real) is None:
            return False
        total = self.result(level_id, real)
        return total is not None and passed(total[0], total[1])

    def result(self, level_id, real=False):
        """(score, max_score) of the last scored attempt, or None if never
        scored. A level with parts adds up its parts. Developer mode gives full
        points to everything that has not really been completed (unless
        real=True)."""
        if level_id in SUBLEVELS:
            parts = [self.result(sub, real) for sub, _ in SUBLEVELS[level_id]]
            if not any(parts):
                return None
            return (sum(p[0] for p in parts if p), MAX_SCORES[level_id])
        rec = self.data["levels"].get(level_id, {})
        if self.dev_mode and not real and not rec.get("completed"):
            return (MAX_SCORES.get(level_id, 0),) * 2
        if "score" in rec and "max_score" in rec:
            return (rec["score"], rec["max_score"])
        return None

    def is_perfect(self, level_id, real=False):
        """Completed with every point (real=True ignores developer mode)."""
        res = self.result(level_id, real)
        return self.is_complete(level_id, real) and res is not None and res[0] >= res[1]

    def is_closed(self, level_id):
        """A level (or part) really completed with full marks is final: it
        opens READ-ONLY, so students can look back at their work but not change
        it. The Introduction is the exception and can always be replayed, and
        developer mode plays everything normally."""
        return (level_id != "intro" and not self.dev_mode
                and self.is_perfect(level_id, real=True))

    def is_failed(self, level_id):
        return bool(self.data["levels"].get(level_id, {}).get("failed"))

    def is_unlocked(self, level_id):
        """Levels unlock in order; part B unlocks when part A is passed. Once
        unlocked, a level stays unlocked (retrying an earlier part doesn't lock
        it again)."""
        if self.dev_mode or self.has_trophy:   # dev mode / hard-mode trophy: all open
            return True
        if level_id in self.data["flags"].get("unlocked", []):
            return True
        if level_id in PARENT:
            subs = [sub for sub, _ in SUBLEVELS[PARENT[level_id]]]
            k = subs.index(level_id)
            ok = self.is_unlocked(PARENT[level_id]) if k == 0 else self.is_complete(subs[k - 1])
        else:
            index = LEVEL_IDS.index(level_id)
            ok = index == 0 or self.is_complete(LEVEL_IDS[index - 1])
        if ok:
            self.data["flags"].setdefault("unlocked", []).append(level_id)
        return ok

    def retry(self, level_id):
        """Erase a part's previous attempt so it can be played again. Retrying a
        trace challenge scrambles the seed (new key). Returns the new seed or None."""
        self.data["levels"].pop(level_id, None)
        if level_id in SEEDED_LEVELS:
            return self.reseed()
        self.save()
        return None

    @property
    def all_complete(self):
        """True once every level has been passed (the menu lock opens).
        Developer mode counts as everything passed."""
        return self.all_passed(real=False)

    def all_passed(self, real=True):
        """Every level passed (real=True: actually played, ignoring dev mode)."""
        return all(self.is_complete(lid, real) for lid in LEVEL_IDS)

    def all_perfect(self, real=True):
        """Every level (and every part) passed with full marks."""
        return all(self.is_perfect(lid, real) for lid in LEVEL_IDS)

    def total_score(self, real=True):
        """(points, max points) over the whole game."""
        got = 0
        for lid in LEVEL_IDS:
            res = self.result(lid, real)
            got += res[0] if res else 0
        return got, sum(MAX_SCORES[lid] for lid in LEVEL_IDS)

    def update_level(self, level_id, **fields):
        self.level(level_id).update(fields)
        self.save()

    def mark_complete(self, level_id, **fields):
        self.update_level(level_id, completed=True, failed=False, **fields)

    def fail_level(self, level_id, score, max_score):
        """Record a failed attempt: the level stays incomplete and starts fresh
        next time. For a seeded level the player also gets a new random seed,
        and every seeded level's progress is cleared. Returns the new seed, or
        None if the seed was kept."""
        fails = int(self.level(level_id).get("fails", 0)) + 1
        new_seed = self.reseed(save=False) if level_id in SEEDED_LEVELS else None
        self.data["levels"][level_id] = {"failed": True, "score": score,
                                         "max_score": max_score, "fails": fails}
        self.save()
        return new_seed

    def reseed(self, save=True):
        """Give the player a new random seed (a new key) and clear the progress
        of every seeded level. Used when a seeded level is failed or restarted
        after an attempt. Returns the new seed."""
        new_seed = random_seed()
        self.data["seed"] = new_seed
        for lid in SEEDED_LEVELS:
            rec = self.data["levels"].pop(lid, None)
            if rec and rec.get("completed"):     # never undo a level already passed
                self.data["levels"][lid] = rec
        if save:
            self.save()
        return new_seed

    def score_text(self, level_id):
        """What the menu prints under a level name: the last score, or 0/max."""
        if not SHOW_REAL_SCORES:
            return PLACEHOLDER_SCORE
        res = self.result(level_id)
        if res is not None:
            return "%s/%s" % (fmt_points(res[0]), fmt_points(res[1]))
        if level_id in MAX_SCORES:
            return "0/%d" % MAX_SCORES[level_id]
        return PLACEHOLDER_SCORE

    # -------------------------------------------------------------- hard mode
    @property
    def hard(self):
        return self.data.setdefault("hard", {})

    @property
    def hard_unlocked(self):
        """Earned with a perfect game; the menu then offers the mode toggle."""
        return bool(self.data.get("hard", {}).get("unlocked"))

    @property
    def hard_active(self):
        """Is the menu showing hard mode right now?"""
        return self.hard_unlocked and bool(self.data.get("hard", {}).get("active"))

    @property
    def has_trophy(self):
        """Every hard level cleared. Shown on the menu table in both modes;
        from then on a new game keeps every level open."""
        return bool(self.data.get("hard", {}).get("trophy"))

    def unlock_hard(self):
        """Unlock hard mode (and switch to it). Gives it a seed the first time."""
        h = self.hard
        h["unlocked"] = True
        h.setdefault("seed", random_seed())
        h.setdefault("levels", {})
        self.set_hard_active(True)

    def set_hard_active(self, on):
        h = self.hard
        h["active"] = bool(on) and self.hard_unlocked
        if h["active"]:
            h.setdefault("seed", random_seed())
            h.setdefault("levels", {})
        self.save()

    @property
    def hard_seed(self):
        h = self.hard
        if not h.get("seed"):
            h["seed"] = random_seed()
        return h["seed"]

    @property
    def hard_specs(self):
        """(S in µs, M / S ratio) of the current hard seed."""
        return hard_specs(self.hard_seed)

    def hard_cleared(self, level_id):
        return bool(self.hard.get("levels", {}).get(level_id, {}).get("cleared"))

    def hard_clear(self, level_id, **fields):
        """Record a cleared hard level. Returns True if that earned the trophy."""
        levels = self.hard.setdefault("levels", {})
        levels[level_id] = {"cleared": True, **fields}
        new_trophy = not self.has_trophy and all(self.hard_cleared(l) for l in HARD_LEVELS)
        if new_trophy:
            self.hard["trophy"] = True
        self.save()
        return new_trophy

    def hard_fail(self, level_id):
        """A failed hard level (wrong answer, time up, or left early): the hard
        seed changes, so the specs S and M and every key change too. Cleared
        levels stay cleared. Returns the new (S, ratio)."""
        h = self.hard
        rec = h.setdefault("levels", {}).setdefault(level_id, {})
        rec["fails"] = int(rec.get("fails", 0)) + 1
        h["seed"] = random_seed()
        h["reseeded"] = True                  # the menu points out the new specs
        self.save()
        return self.hard_specs

    # --------------------------------------------------------------- settings
    def setting(self, name):
        return bool(self.data["settings"].get(name, True))

    def toggle_setting(self, name):
        self.data["settings"][name] = not self.setting(name)
        self.save()
        return self.data["settings"][name]

    # DEV MODE (temporary, for testing): unlocks every level. It is stored with
    # the settings so it survives NEW GAME. Remove with the menu button.
    @property
    def dev_mode(self):
        return bool(self.data["settings"].get("dev_mode", False))

    def toggle_dev_mode(self):
        self.data["settings"]["dev_mode"] = not self.dev_mode
        self.save()
        return self.dev_mode

    def flag(self, name):
        return bool(self.data["flags"].get(name))

    def set_flag(self, name, value=True):
        self.data["flags"][name] = value
        self.save()

    # ------------------------------------------------------- question pools
    def pick_question(self, key, pool_size, hold=False):
        """Pick a random index into a question pool of `pool_size` items that is
        never the same as the one picked last time for `key`.

        hold=True keeps the pick until release_question(key) is called, so a
        player who leaves a level and comes back sees the same question (and
        can't re-roll for an easier one)."""
        flags = self.data["flags"]
        held = flags.setdefault("q_held", {})
        if hold and key in held and 0 <= held[key] < pool_size:
            return held[key]
        last = flags.setdefault("q_last", {}).get(key)
        choices = [i for i in range(pool_size) if i != last] or list(range(pool_size))
        index = random.choice(choices)
        flags["q_last"][key] = index
        if hold:
            held[key] = index
        self.save()
        return index

    def release_question(self, key):
        """Forget a held pick: the next pick_question draws a new question."""
        if self.data["flags"].get("q_held", {}).pop(key, None) is not None:
            self.save()
