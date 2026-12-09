"""
timing_rules.py -- Level 1 (timing attack): the simulator, hints and the
short-answer grader. The screens are in screens/screen_level1.py.

A smart-lock microcontroller computes modular exponentiation with
square-and-multiply using a secret 16-bit exponent. For every key bit it
SQUARES (S); if the bit is 1 it also MULTIPLIES (M). The player measures the
total execution time over many runs and must infer how many key bits are 1.

Model:
    T = (#S * S) + (#M * M) + jitter
    #S = 16, #M = number of 1 bits (Hamming weight of the key)
    M = 1.5 * S,  jitter ~ N(0, sigma_j),  sigma_j = L1_JITTER_SIGMA_IN_TM * M
    ALL of these numbers come from content/config.py -- change them there.
    Bit-count submission: 3 attempts, 3 / 2 / 1 points, told only correct/incorrect

score_with_rubric() is the short-answer grader shared by Levels 1-3, and _T
holds the keyword patterns the rubrics are built from.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

import numpy as np

import config as cfg


# =============================================================================
#  Simulation
# =============================================================================

# The numbers come from config.py so there is one place to tune the game.
KEY_BITS = cfg.KEY_BITS
T_S_US = cfg.T_S_US                                # one square, µs (told to student)
T_M_US = cfg.T_M_US                                # one multiply (told as 1.5 * t_S)
JITTER_SIGMA_US = cfg.L1_JITTER_SIGMA_IN_TM * T_M_US  # run-to-run jitter
MIN_RUNS, MAX_RUNS = cfg.L1_MIN_RUNS, cfg.L1_MAX_RUNS
MAX_ATTEMPTS = cfg.MAX_ATTEMPTS
MAX_BATCHES = cfg.L1_MAX_BATCHES                   # one legend colour each
MIN_ONES, MAX_ONES = cfg.MIN_ONES, cfg.MAX_ONES


def seed_for(student_id: str, level: str = "level1") -> int:
    """Deterministic per-student seed so every student gets a different key."""
    digest = hashlib.sha256(f"{student_id.strip().lower()}|{level}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


@dataclass
class TimingSimulator:
    student_id: str
    # Hard mode seeds its own device specs and adds noise; normal play uses
    # the config.py numbers.
    t_s_us: float = T_S_US
    t_m_us: float = T_M_US
    jitter_us: float = JITTER_SIGMA_US
    rng: np.random.Generator = field(init=False)
    key: int = field(init=False)

    def __post_init__(self) -> None:
        self.rng = np.random.default_rng(seed_for(self.student_id))
        # Real exponents have the top bit set; keep the weight away from the
        # extremes so the answer is not guessable.
        while True:
            key = int(self.rng.integers(0, 1 << KEY_BITS)) | (1 << (KEY_BITS - 1))
            if MIN_ONES <= bin(key).count("1") <= MAX_ONES:
                break
        self.key = key

    @property
    def ones(self) -> int:
        return bin(self.key).count("1")

    def operation_sequence(self) -> str:
        """'S' / 'SM' per bit, MSB first -- what the chip actually executes."""
        bits = format(self.key, f"0{KEY_BITS}b")
        return "".join("SM" if b == "1" else "S" for b in bits)

    def run_batch(self, n: int) -> np.ndarray:
        """Total execution time (µs) of n independent runs."""
        n = int(np.clip(n, MIN_RUNS, MAX_RUNS))
        base = KEY_BITS * self.t_s_us + self.ones * self.t_m_us
        return base + self.rng.normal(0.0, self.jitter_us, size=n)


def points_for_attempt(attempt: int) -> int:
    """Attempt 1 -> 3 pts, attempt 2 -> 2 pts, attempt 3 -> 1 pt."""
    return max(0, 4 - attempt)


# =============================================================================
#  Short-answer scoring (rubric points 1 & 2)
# =============================================================================

_T = {
    "mult": r"multipl\w*|\bmul\b|\bm\b|\bs\s*\+\s*m\b",
    "one": r"\b1\b|\bones?\b|\b1s\b|\b1-bits?\b|\bset\b|\bhigh\b|\bnon-?zero\b",
    "time": r"\btim(e|es|ing|ed)\b|\bduration\b|\blonger\b|\bslower\b|\bexecution\b"
            r"|\bruntime\b|\btakes?\b|\bclock\b|\bcycles?\b",
    "count": r"\bhow many\b|\bnumber\b|\bcount\w*\b|\bamount\b|\bhamming weight\b"
             r"|\bweight\b|\btotal\b|\bquantity\b",
    "where": r"\bwhere\b|\bpositions?\b|\blocations?\b|\border\b|\bwhich (bits?|ones?)\b"
             r"|\bsequence\b|\bplaces?\b|\bindex\w*\b|\barrangement\b",
    "neg": r"\bnot\b|n't\b|\bno\b|\bcannot\b|\bnever\b|\bwithout\b|\bunable\b|\bimpossible\b",
}
_RX = {k: re.compile(v, re.IGNORECASE) for k, v in _T.items()}

RUBRIC = [
    # (id, needs-in-same-sentence, description shown after submitting, hint if missed)
    ("R1", ("mult", "one"),
     "A multiply happens only when a key bit is 1, so control flow depends on the key.",
     "What extra operation does the chip perform, and for which key bits?"),
    ("R2a", ("time", "count"),
     "Total time reveals how many bits are 1 …",
     "What exactly can you compute from the average total time?"),
    ("R2b", ("where", "neg"),
     "… but not where they are.",
     "Is there anything about the key that the total time can NOT tell you?"),
]


# Points per rubric item in the retro Level 1 screen (explanation worth 7 in total).
RUBRIC_POINTS = {"R1": 3, "R2a": 2, "R2b": 2}
SA_MAX_POINTS = sum(RUBRIC_POINTS.values())


# Progressive hints for the bit-count puzzle. The last one only unlocks after a
# wrong attempt, so a student can't skip straight to the method.
HINTS = [
    "Every run does exactly 16 squares, no matter what the key is. The only thing "
    "that changes the run time is how many multiplies happen.",
    "Don't trust a single run: jitter moves it by more than one multiply. Use the MEAN "
    "time, and add batches until the running mean stops moving.",
    "Take the mean time, subtract the time of the 16 squares, then divide what is "
    "left by the time of one multiply. Round to the nearest whole number.",
]
HINT_LOCKED_UNTIL_WRONG = 2  # index of the hint that needs a wrong attempt first


def hint_unlocked(index: int, wrong_attempts: int) -> bool:
    """Used by the retro Level 1 screen: hint 1 (index 0) is open from the start,
    and each further hint needs one more wrong attempt (hint 2 after 1, hint 3 after 2)."""
    return wrong_attempts >= index


# Little words that real sentences are full of and keyword lists are not.
# (Words that are also answer keywords here, like "not", "same" or "one", are
# deliberately left out so a list of keywords can't pass for a sentence.)
_FUNCTION_WORDS = set("""
a an the this that these those it its it's is are was were be been being am do does
did has have had will would can could should may might must of to in on at by for
from with as into onto than then so because since but and or which who what how why
there their they them we you your i me my he she his her about after before through
up down over again still very too also just while
""".split())


def _normalise(text: str) -> str:
    """Make common ways of writing things look alike before matching."""
    t = text.replace("\u2019", "'")
    t = re.sub(r"\b([01])'s\b", r"\1s", t)                  # 1's -> 1s
    t = re.sub(r"\bt_?m\b", "t_M multiply", t, flags=re.I)    # t_M is the multiply time
    t = re.sub(r"\bt_?s\b", "t_S square", t, flags=re.I)      # t_S is the square time
    t = re.sub(r"(?<=\w)/(?=\w)", " / ", t)                     # noise/jitter -> noise / jitter
    for rx, good in _TYPOS:                                     # forgive common misspellings
        t = rx.sub(good, t)
    return t


# Common misspellings of answer keywords, so a typo doesn't cost a rubric point.
_TYPOS = [(re.compile(r, re.I), good) for r, good in (
    (r"\bmu(l|ll|lt|tl|il|li)(t|tt)?i?(p|pp)l?(y|ies|ied|ying|ication)\b", "multiply"),
    (r"\bmulitpl\w*|\bmultipul\w*|\bmuliplication\b", "multiply"),
    (r"\ba(v|vv)(e|a)?r(a|e)?g(e|es|ed|ing)?\b", "average"),
    (r"\bsq(au|uar|aure|are|ure)\w*", "square"),
    (r"\bnos(i|ie|ei)\w*|\bnoize\w*", "noise"),
    (r"\bjit(t)?er(s|ing|y)?\b|\bjiter\w*", "jitter"),
    (r"\bha(m|mm)(m)?ing\b", "Hamming"),
    (r"\bsubstract\w*", "subtract"),
    (r"\bsignel\w*|\bsingal\w*", "signal"),
)]


def _is_prose(words: list[str]) -> bool:
    """True for a real sentence, False for a fragment or a list of keywords."""
    if len(words) < 3:
        return False
    small = sum(1 for w in words if w.lower() in _FUNCTION_WORDS)
    return small >= 1 and small / len(words) >= 0.1


def _sentences(text: str, rx: dict | None = None) -> list[str]:
    """Split into sentences, dropping fragments and keyword lists. `rx` is
    unused but kept for older callers."""
    parts = re.split(r"(?<=[.!?])\s+|\n+", _normalise(text).strip())
    return [p for p in parts if _is_prose(re.findall(r"[\w'+-]+", p))]


def score_with_rubric(text: str, rubric, rx: dict) -> list[tuple[str, bool, str, str]]:
    """Score `text` against any rubric [(id, needs, description, hint), ...].

    An item is met when every entry of `needs` is found in ONE
    real sentence, or in two or three sentences next to each other (students often
    split one idea over sentences: "A 1 bit adds a multiply. That takes longer.").
    Common misspellings of keywords are forgiven (see _TYPOS).
    An entry is a key of `rx`, or several keys joined by "|" meaning any one of
    them will do ("one|mult"). Fragments and keyword lists don't count.
    Also used by Levels 2 and 3."""
    sents = _sentences(text)
    windows = (sents + [a + " " + b for a, b in zip(sents, sents[1:])]
               + [" ".join(t) for t in zip(sents, sents[1:], sents[2:])])
    out = []
    for rid, needs, desc, hint in rubric:
        met = any(all(any(rx[k].search(w) for k in n.split("|")) for n in needs)
              for w in windows)
        out.append((rid, met, desc, hint))
    return out


def score_short_answer(text: str) -> list[tuple[str, bool, str, str]]:
    """Level 1: return [(rubric_id, met, description, hint), ...]."""
    return score_with_rubric(text, RUBRIC, _RX)
