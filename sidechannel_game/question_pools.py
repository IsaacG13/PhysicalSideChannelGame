"""
question_pools.py -- the short-answer questions of Levels 1, 2 and 3.

Each level has a POOL of 5 questions. When a player reaches the short-answer
step, one is picked at random, and never the same one as that player got the
last time they played the level (see progress.SaveData.pick_question). The
pick is held until the answer is submitted (or the level is restarted), so
leaving the level and coming back does not re-roll it.

Every question is worth 7 points, split over three rubric items (3 + 2 + 2),
so the level total stays 10 (3 for the key / bit count + 7 for the answer).

A question is a dictionary:
    "question": the text shown to the player
    "rubric":   [(id, needs, shown-when-met, hint-when-missed), ...]
                An item is met when ONE real sentence of the answer matches
                every pattern named in `needs` (the keys of PATTERNS below).
    "points":   {rubric id: points}
    "explanation": paragraphs shown by SEE FULL EXPLANATION (EXPLANATIONS below)

TINKER: edit, add or swap questions freely; keep 7 points per question (or
change MAX_SCORE in the level screens). Run  python selftest.py  afterwards:
it checks that each question has a full-marks sample answer in SAMPLES.
"""

import re

import game_with_hints as g
import power_rules

# --------------------------------------------------------------- patterns
# Level 1 and Levels 2/3 patterns, plus a few more used by the questions here.
_T = {
    **g._T,
    **power_rules._T,
    "jitter": r"\bjitter\w*\b|\bnois\w*\b|\brandom\w*\b|\bvar(y|ies|ied|iation)\b"
              r"|\bfluctuat\w*\b|\bspread\b|\bscatter\w*\b|\bwobbl\w*\b",
    "square": r"\bsquar\w*\b|\bs\b",
    "subtract": r"\bsubtract\w*\b|\bminus\b|\btake away\b|\btaking away\b|\bremov\w*\b"
                r"|\bdeduct\w*\b|\bleft over\b|\bleftover\b|\bwhat is left\b",
    "divide": r"\bdivid\w*\b|\bdivision\b|\bper multipl\w*\b|\bsplit\w*\b|\bratio\b"
              r"|\bhow many multipl\w*\b",
    "order": r"\bleft\b|\bright\b|\bfirst\b|\btop\b|\bstart\w*\b|\bin order\b|\border\b"
             r"|\bmost significant\b|\bbit 15\b|\bone (at a time|by one)\b|\bsequence\b",
    "depend": r"\bdepend\w*\b|\bbased on\b|\bdetermin\w*\b|\bcontrol\w*\b|\bdecid\w*\b"
              r"|\bchanges? with\b|\bonly when\b|\bonly if\b|\bif\b|\bwhen\b",
    "signal": r"\bsignal\b|\bpatterns?\b|\bblocks?\b|\bshape\b|\bsegments?\b"
              r"|\boperations?\b",
    "repeat": r"\brepeat\w*\b|\bsame (every|each)\b|\bidentical\b|\bevery (run|time|trace)\b"
              r"|\beach (run|time|trace)\b|\bconsistent\w*\b|\bdoes ?n[o']t change\b"
              r"|\bnever changes?\b",
    "sqrt": r"\bsqrt\b|\bsquare root\b|\broot\b|\bhalve\w*\b|\bhalf\b|\bhalved\b"
            r"|\b2 times smaller\b|\btwice as (small|clean|clear)\b"
            r"|\bfactor of (2|two)\b|\bby (2|two)\b|\b(2|two) ?x\b|\b50 ?%",
    "neg": g._T["neg"] + r"|\bnothing\b|\bunrelated\b|\bindependent\b|\birrelevant\b"
           r"|\bdoes ?n[o']t matter\b|\bunable\b",
}
# Wider wording accepted for some shared patterns (both levels' lists are reused).
_T["count"] += (r"|\b\d+\s+(ones?|1s|multipl\w*|bits?)\b|\bcalculat\w*\b|\bwork out\b"
                r"|\bfigure out\b|\bhow much\b")
_T["hw"] += (r"|\bnumbers?\b|\bworking on\b|\bprocess\w*\b|\bcalculat\w*\b"
             r"|\bintermediate\b|\bresults?\b|\boperands?\b|\bhow many (1s|ones|1 bits)\b")
_T["signal"] += (r"|\bsquar\w*\b|\bmultipl\w*\b|\bindividual\w*\b|\bseparate\w*\b"
                 r"|\bevery bit\b|\beach bit\b|\bsteps?\b|\btraces?\b|\bpower\b")
_T["always"] += (r"|\b(0|zero)[- ]?bits?\b|\bzeros\b|\bextra multipl\w*\b|\bdummy\b"
                 r"|\bwaste\w*\b|\bno matter what\b|\bconstant[- ]time\b")
_T["cancel"] += (r"|\bremov\w*\b|\bclean\w*\b|\bsmooth\w*\b|\bget rid\b|\bfilter\w*\b"
                 r"|\baway\b|\bbalanc\w*\b|\bevens? out\b|\bevened out\b|\bwash\w* out\b")
_T["noise"] += r"|\berrors?\b|\bvariation\w*\b|\bvar(y|ies)\b"
_T["same"] += r"|\bequal\b|\bindistinguishable\b|\bcan(no|')t (tell|distinguish)\b"
PATTERNS = {k: re.compile(v, re.IGNORECASE) for k, v in _T.items()}

P = {"R1": 3, "R2": 2, "R3": 2}           # the usual 3 + 2 + 2 split

# =============================================================================
# LEVEL 1  -  timing
# =============================================================================
LEVEL1 = [
    {   # 1: the original question
        "question": ("In a few full sentences: why does the lock's total execution time "
                     "reveal how many key bits are 1? Is there anything about the key "
                     "that timing cannot tell you, and why?"),
        "rubric": g.RUBRIC,
        "points": dict(g.RUBRIC_POINTS),
    },
    {   # 2: why average
        "question": ("In a few full sentences: why did you need to average many timing "
                     "runs instead of trusting a single run? What does the average time "
                     "tell you about the key?"),
        "rubric": [
            ("R1", ("jitter", "time"),
             "Every run's time is moved by random jitter, so one run is unreliable.",
             "What makes two runs with the same key take different times?"),
            ("R2", ("avg", "cancel"),
             "Averaging many runs cancels the jitter out.",
             "What happens to random jitter when you average many runs?"),
            ("R3", ("count", "one"),
             "The mean time reveals how many key bits are 1.",
             "What exactly can you work out from the average time?"),
        ],
        "points": P,
    },
    {   # 3: the arithmetic
        "question": ("A leakage model links what a chip works on to what you can "
                     "measure. What is the leakage model for the lock's run time? What "
                     "formula did you use to calculate execution time? What did you "
                     "subtract from the mean time and how did this value help you find "
                     "the number of 1 bits?"),
        "rubric": [
            ("R1", ("mult|hw", "one"),
             "The leakage model: each 1 bit adds one multiply, so the time grows with "
             "the number of 1 bits (the Hamming weight) of the key.",
             "How does the run time depend on the key? Which key bits add time?"),
            ("R2", ("subtract", "square"),
             "First subtract the time of the 16 squares, which every key needs.",
             "Which part of the total time is the same for every key? Remove it."),
            ("R3", ("divide", "mult"),
             "Then divide what is left by the time of one multiply.",
             "How do you turn the leftover time into a number of multiplies?"),
        ],
        "points": P,
    },
    {   # 4: two keys, same count
        "question": ("Two different keys both have six 1 bits, but in different "
                     "positions. In a few full sentences: using the lock's timing leakage "
                     "model, could the timing attack tell these keys apart? Explain why "
                     "or why not. What do these two keys do the exact same?"),
        "rubric": [
            ("R1", ("time", "same"),
             "No: both keys take the same time on average.",
             "Compare the average run time of the two keys."),
            ("R2", ("count|hw", "one|mult"),
             "The leakage model: time only depends on how many bits are 1 (the key's "
             "Hamming weight).",
             "In the timing leakage model, what is the only property of the key that "
             "changes the total time?"),
            ("R3", ("where", "neg"),
             "It cannot reveal where the 1 bits are.",
             "Is there anything about the 1 bits that the total time can NOT tell you?"),
        ],
        "points": P,
    },
    {   # 5: the defence
        "question": ("In a few full sentences: what causes the timing leak in this lock, "
                     "and how could the designer change the code so that timing reveals "
                     "nothing about the key?"),
        "rubric": [
            ("R1", ("mult", "one"),
             "The leak: a multiply happens only for 1 bits, so time depends on the key.",
             "Which operation happens for some key bits but not others?"),
            ("R2", ("mult", "always"),
             "Fix: do a multiply on every bit (and throw it away for 0 bits).",
             "What could the lock do on a 0 bit so it looks like a 1 bit?"),
            ("R3", ("time", "same"),
             "Then every key takes the same time (constant time).",
             "After the fix, how does the run time of one key compare with another?"),
        ],
        "points": P,
    },
]

# =============================================================================
# LEVEL 2  -  simple power analysis
# =============================================================================
_L2 = power_rules.LEVELS["level2"]
LEVEL2 = [
    {   # 1: the original question
        "question": _L2["question"],
        # same rubric as power_rules, but R1 also accepts "an extra / longer block"
        "rubric": [(("R1", ("mult|long", "one")) + r[2:]) if r[0] == "R1" else r
                   for r in _L2["rubric"]],
        "points": dict(_L2["points"]),
    },
    {   # 2: power vs timing
        "question": ("In Level 1, timing only told you HOW MANY key bits were 1. In a few "
                     "full sentences: why can one power trace reveal the whole key?"),
        "rubric": [
            ("R1", ("signal", "order"),
             "The trace shows every operation separately, in order.",
             "What does a power trace show that a single total time does not?"),
            ("R2", ("mult", "one"),
             "A 1 bit adds a multiply block, so each bit can be read on its own.",
             "What extra operation shows up in the trace, and for which key bits?"),
            ("R3", ("time", "count"),
             "Total time only adds everything up, which gives just the count of 1 bits.",
             "Why did the total time only give you a count?"),
        ],
        "points": P,
    },
    {   # 3: block heights
        "question": ("Some blocks in the trace are taller than others. In a few full "
                     "sentences: what does the game's leakage model say makes a block "
                     "tall, and why can you still read the key from the trace?"),
        "rubric": [
            ("R1", ("height", "hw"),
             "Hamming weight leakage model: a block's height follows the number of 1 "
             "bits in the data being processed.",
             "In the game's leakage model, what decides how much current one operation "
             "draws?"),
            ("R2", ("height", "bit", "neg"),
             "So the height does not tell you the key bit.",
             "Does a tall block mean a 1 bit? Say what the height does NOT tell you."),
            ("R3", ("mult", "long"),
             "The key is read from the length: a multiply makes a segment longer.",
             "What part of the trace DOES change with the key bit?"),
        ],
        "points": P,
    },
    {   # 4: step by step reading
        "question": ("In a few full sentences: describe how you read the key bits from "
                     "the trace, step by step. What does a short segment mean, and what "
                     "does a long one mean?"),
        "rubric": [
            ("R1", ("long", "one"),
             "A long segment (square then multiply) is a 1 bit.",
             "Which kind of segment is a 1 bit?"),
            ("R2", ("zero", "long"),
             "A short segment (a square on its own) is a 0 bit.",
             "Which kind of segment is a 0 bit?"),
            ("R3", ("order", "bit"),
             "Read the segments left to right, starting with the top bit (bit 15).",
             "In which order do the segments appear in the trace?"),
        ],
        "points": P,
    },
    {   # 5: why SPA works at all
        "question": ("In a few full sentences: what is it about the lock's code that "
                     "makes simple power analysis possible? Why does the power trace "
                     "depend on the key?"),
        "rubric": [
            ("R1", ("mult", "one"),
             "The lock multiplies only when a key bit is 1.",
             "Which operation happens for some key bits but not others?"),
            ("R2", ("depend", "bit"),
             "So the sequence of operations depends on the key.",
             "What decides which operations the chip runs?"),
            ("R3", ("height", "signal"),
             "Every operation draws power, so it shows up as its own block in the trace.",
             "How does an operation show up in a power measurement?"),
        ],
        "points": P,
    },
]

# =============================================================================
# LEVEL 3  -  signal-to-noise ratio
# =============================================================================
_L3 = power_rules.LEVELS["level3"]
LEVEL3 = [
    {   # 1: the original question
        "question": _L3["question"],
        "rubric": _L3["rubric"],
        "points": dict(_L3["points"]),
    },
    {   # 2: why averaging works
        "question": ("In a few full sentences: why can't you read the key from one noisy "
                     "trace, and why does averaging many traces make the key readable? "
                     "Use the game's leakage model to say what stays the same from one "
                     "trace to the next."),
        "rubric": [
            ("R1", ("avg", "noise", "cancel"),
             "Averaging cancels the random noise.",
             "What happens to random noise when you average many traces?"),
            ("R2", ("noise", "signal"),
             "In a single trace the noise is as large as the signal and hides the blocks.",
             "Compare the size of the noise with the size of the blocks in one trace."),
            ("R3", ("hw", "repeat"),
             "By the Hamming weight model each block's height follows the data, and the "
             "lock processes the same data on every run, so the signal repeats and "
             "survives averaging.",
             "What does the leakage model say a block depends on, and does that change "
             "from one trace to the next?"),
        ],
        "points": P,
    },
    {   # 3: square-root law
        "question": ("In a few full sentences: what happens to the noise when you average "
                     "four times as many traces? Why does a handful of traces still not "
                     "show the key?"),
        "rubric": [
            ("R1", ("noise", "sqrt"),
             "The noise shrinks like the square root of N: 4x the traces halves it.",
             "How fast does the noise shrink as you add traces?"),
            ("R2", ("avg", "noise", "cancel"),
             "Averaging cancels out random noise but keeps the repeating signal.",
             "What does averaging do to random noise?"),
            ("R3", ("noise", "signal"),
             "With only a few traces the noise is still bigger than the signal.",
             "With few traces, how does the leftover noise compare with the blocks?"),
        ],
        "points": P,
    },
    {   # 4: what SNR is
        "question": ("In a few full sentences: what is the signal-to-noise ratio (SNR) "
                     "of a power trace, and how does averaging many traces raise it?"),
        "rubric": [
            ("R1", ("signal", "noise"),
             "The SNR compares the size of the signal (the blocks) with the size of "
             "the noise.",
             "What two things does the SNR compare?"),
            ("R2", ("avg", "noise", "cancel"),
             "Averaging shrinks the random noise.",
             "What does averaging do to random noise?"),
            ("R3", ("signal", "repeat"),
             "The lock's signal repeats exactly in every trace, so it keeps its size "
             "while the noise shrinks, and the SNR goes up.",
             "Does the signal change from one trace to the next?"),
        ],
        "points": P,
    },
    {   # 5: heights vs lengths
        "question": ("In a noisy trace the block heights jump around. In a few full "
                     "sentences: what does the game's leakage model say the heights "
                     "depend on, how do you read the key bits from the averaged trace "
                     "instead, and why does averaging make that possible?"),
        "rubric": [
            ("R1", ("height", "hw"),
             "Hamming weight leakage model: the heights follow the number of 1 bits in "
             "the data being processed, not the key bit.",
             "In the game's leakage model, what decides how tall a block is?"),
            ("R2", ("long", "mult"),
             "A 1 bit adds a multiply, so its segment is longer: the key is in the "
             "lengths of the segments, not the heights.",
             "Which part of the trace shows the key bit?"),
            ("R3", ("avg", "noise", "cancel"),
             "Averaging cancels the random noise, so the segment lengths become clear.",
             "What does averaging do to the noise that hides the segments?"),
        ],
        "points": P,
    },
]

POOLS = {"level1": LEVEL1, "level2": LEVEL2, "level3": LEVEL3}


# The "SEE FULL EXPLANATION" text for each question, in the same order as the
# pools: a model answer to exactly that question. Question 1 of Levels 2 and 3
# is the original question, whose explanation lives in power_rules.py.
EXPLANATIONS = {
    "level1": [
        [   # question 1
            ("Every run does one square for each of the 16 key bits. A 1 bit adds a "
             "multiply on top, and a multiply takes extra time, so every 1 bit adds "
             "one multiply time to the total."),
            ("So the total time is a direct count of the 1 bits: T = 16 × S + "
             "(number of 1 bits) × M + jitter."),
            ("What timing cannot tell you is WHERE the 1 bits are. The total only "
             "adds the operations up: a multiply early in the key costs exactly as "
             "much as one at the end, so every key with the same number of 1 bits "
             "takes the same time."),
        ],
        [   # question 2
            ("Each run's time is pushed up or down by random jitter of about ±1 "
             "multiply, so a single run can't be trusted: it can easily be off by a "
             "whole 1 bit."),
            ("The jitter is random, so when you average many runs the ones that came "
             "out too slow and the ones that came out too fast cancel each other. The"
             " more runs, the closer the mean gets to the true time."),
            ("The mean time tells you HOW MANY key bits are 1 (subtract the 16 "
             "squares, divide by one multiply). It does not tell you where those bits"
             " are."),
        ],
        [   # question 3
            ("The leakage model for timing: each 1 bit makes the lock do an extra "
             "multiply after its square, and every multiply adds the same time, M. "
             "So T = 16 × S + HW × M, where HW is the Hamming weight of the key "
             "(its number of 1 bits)."),
            ("Every key does 16 squares, so first subtract 16 × S from the mean "
             "time: what is left over is the time spent on multiplies."),
            ("Then divide that leftover by M to get the number of multiplies, which"
             " is the number of 1 bits. Round to a whole number, because jitter "
             "leaves a small remainder."),
        ],
        [   # question 4
            ("No. Both keys do 16 squares and 6 multiplies, so on average they take "
             "exactly the same time."),
            ("The lock's timing leakage model is T = 16 × S + HW × M: the total "
             "time depends only on the key's Hamming weight - HOW MANY bits are 1 (how"
             " many multiplies are done) - not on the order in which they are done."),
            ("So timing cannot tell you where the 1 bits are, and cannot tell these "
             "two keys apart. That needs a measurement that shows each operation "
             "separately - the power trace in Level 2."),
        ],
        [   # question 5
            ("The leak is in the code: the lock only multiplies when a key bit is 1, "
             "so the more 1 bits, the longer it runs. The run time depends on the "
             "key."),
            ("The fix is to multiply on EVERY bit and simply throw the result away "
             "when the bit is 0 (square-and-multiply-always)."),
            ("Then every key does 16 squares and 16 multiplies and takes the same "
             "time: the code runs in constant time, and timing reveals nothing about "
             "the key."),
        ],
    ],
    "level2": [_L2["explanation"]] + [
        [   # question 2
            ("A power trace records the chip's current draw over time, so every "
             "square and multiply shows up as its own block, one after another, in "
             "the order the key bits are processed."),
            ("A 1 bit adds a multiply block after its square, so each bit's segment "
             "can be read as a 0 or a 1 on its own, left to right."),
            ("In Level 1 the total time added all of those operations into one "
             "number. A sum only shows how many multiplies there were (the count of 1"
             " bits), not where they are."),
        ],
        [   # question 3
            ("The game uses the Hamming weight leakage model: a block's height is the "
             "supply current, which follows the Hamming weight (the number of 1 bits)"
             " of the 32-bit data word the chip is working on at that moment."),
            ("That data changes all the time and has nothing to do with the key bit, "
             "so a tall block does not mean a 1 bit, and a short block does not mean "
             "a 0."),
            ("The key is read from the LENGTH of each segment instead: a 1 bit adds a"
             " multiply, which makes its segment longer than a square on its own."),
        ],
        [   # question 4
            ("Start at the left: the first segment is the top bit of the key (bit "
             "15), and the other bits follow in order to the right."),
            ("A short segment is a square on its own: a 0 bit. A long segment is a "
             "square followed by a multiply (which lasts 1.5 times as long as a "
             "square): a 1 bit."),
            ("Go along the trace one segment at a time, zooming in where needed, and "
             "write down a 0 or a 1 for each until you have all 16 bits. Ignore the "
             "block heights: they follow the data, not the key."),
        ],
        [   # question 5
            ("The lock's code multiplies only when a key bit is 1, and skips the "
             "multiply when the bit is 0."),
            ("So the sequence of operations the chip runs - a square, or a square "
             "plus a multiply - depends directly on each key bit."),
            ("Every operation draws power, so each one appears as its own block in "
             "the trace. Reading the sequence of blocks reads the key: that is simple"
             " power analysis."),
        ],
    ],
    "level3": [_L3["explanation"]] + [
        [   # question 2
            ("In a single trace the random noise is as large as the signal itself, so"
             " the square and multiply blocks are buried and can't be read."),
            ("By the Hamming weight leakage model, each block's height follows the "
             "data the chip is working on. The lock does exactly the same operations "
             "on the same data on every run, so its signal is identical in every "
             "trace, while the noise is different each time."),
            ("When you average many traces the random noise cancels out (it shrinks "
             "like 1/√N) but the repeating signal stays, so the blocks appear and the"
             " key can be read as in Level 2."),
        ],
        [   # question 3
            ("Averaging N traces shrinks random noise by about the square root of N. "
             "Four times as many traces therefore halves the noise; 100 traces cut it"
             " to a tenth."),
            ("Averaging cancels the noise because it is random, while the lock's "
             "signal repeats exactly in every trace and survives."),
            ("With only a handful of traces the leftover noise is still about as big "
             "as the blocks, so the segments blur together. You need enough traces "
             "for the noise to drop well below the signal."),
        ],
        [   # question 4
            ("The signal-to-noise ratio (SNR) compares the size of the signal, the "
             "square and multiply blocks, with the size of the random noise. In a "
             "single trace the noise is as large as the blocks, so the SNR is low."),
            ("Averaging many traces shrinks the random noise, by about the square "
             "root of the number of traces."),
            ("The lock does exactly the same work on every run, so its signal repeats "
             "and keeps its full size in the average. The noise shrinks and the signal"
             " doesn't, so the SNR rises: four times the traces doubles it."),
        ],
        [   # question 5
            ("The game's leakage model is the Hamming weight model: each block's "
             "height follows the number of 1 bits in the data word being processed. "
             "That data changes from block to block, so the heights move about, but "
             "they follow the data, not the key bit."),
            ("The key is in the lengths instead: a 1 bit adds a multiply after the "
             "square, so its segment is longer than the segment of a 0 bit, which is "
             "a square on its own."),
            ("In one trace the noise hides where the segments start and end. "
             "Averaging cancels the random noise while the signal repeats, so the "
             "segment lengths become clear enough to read."),
        ],
    ],
}
STRUGGLING_NOTE = ("Struggling? It is recommended to look over the introduction and "
                   "the trace challenge information again.")
for _lid, _pool in POOLS.items():
    for _q, _text in zip(_pool, EXPLANATIONS[_lid]):
        _q["explanation"] = list(_text) + [STRUGGLING_NOTE]


def model_answer_lines(question, C, fonts):
    """(text, colour, font, pady) lines of the SEE FULL EXPLANATION box."""
    lines = [("THE QUESTION", C["amber"], fonts["label"], (0, 2)),
             (question["question"], C["muted"], fonts["small"], (0, 8)),
             ("A MODEL ANSWER", C["amber"], fonts["label"], (4, 2))]
    lines += [(t, C["text"], fonts["small"], (0, 8)) for t in question["explanation"]]
    return lines


def answered(save, level_id, current=None):
    """The question whose explanation to show: the one on screen if there is
    one, else the one the player last answered in part B (else question 1)."""
    if current is not None:
        return current
    rec = save.data["levels"].get(level_id + "b", {})
    index = rec.get("question", 0)
    pool = POOLS[level_id]
    return pool[index if 0 <= index < len(pool) else 0]


def pick(save, level_id):
    """The question this player answers now: random, never the same as their
    previous one, and held until release(). Returns (index, question)."""
    pool = POOLS[level_id]
    index = save.pick_question("sa_" + level_id, len(pool), hold=True)
    return index, pool[index]


def release(save, level_id):
    """Forget the held question (after submitting, or on restart)."""
    save.release_question("sa_" + level_id)


def score(question, text):
    """[(rubric_id, met, description, hint), ...] for an answer to `question`.
    A "|" in a rubric entry means either pattern will do (e.g. "one|mult")."""
    keys = {k for _, needs, _, _ in question["rubric"] for n in needs for k in n.split("|")}
    rx = {k: PATTERNS[k] for k in keys}
    return g.score_with_rubric(text, question["rubric"], rx)


def max_points(question):
    return sum(question["points"].values())


# Full-marks sample answers, one per question (checked by selftest.py).
SAMPLES = {
    "level1": [
        "A multiply only happens when a key bit is 1, so more ones mean more work. "
        "The total execution time therefore tells you how many bits are 1. "
        "But it does not tell you where those bits are in the key.",
        "Each run's time is shifted by random jitter, so one measurement is unreliable. "
        "When you average a lot of runs together, the jitter cancels out and the mean settles down. "
        "The mean time then reveals the number of key bits that are 1.",
        "The leakage model is that each 1 bit makes the chip do one extra multiply, which takes time. "
        "First I subtract the time of the sixteen squares that every key needs. "
        "Then I divide what is left over by the time of one multiply to get the count.",
        "No, both keys would take the same time on average when you measure them. "
        "In the leakage model the time only depends on the number of bits that are 1 in the key. "
        "Timing cannot show where in the key the ones are placed.",
        "The leak is that a multiply only happens when the key bit is 1. "
        "The designer could perform a dummy multiply on every bit of the key. "
        "Then the total time would be the same for every possible key.",
    ],
    "level2": [
        "A 1 bit adds a multiply block right after the square in the trace. "
        "So the segment for a 1 bit is longer than the segment for a 0 bit. "
        "The height of each block follows the Hamming weight of the data being processed.",
        "The power trace shows every operation as its own block in order from left to right. "
        "Each 1 bit adds a multiply after the square so every bit can be read separately. "
        "The total time just adds everything up and gives only the count of ones.",
        "The height of a block follows the Hamming weight of the data word being processed. "
        "So the height of a block does not tell you anything about the key bit. "
        "Instead a multiply makes the segment of a 1 bit longer than a 0 bit.",
        "I looked for a long segment where a square is followed by a multiply, which is a 1. "
        "A short segment with only a square on its own is a 0 bit. "
        "I read the segments in order from left to right starting at the top bit of the key.",
        "The lock only does a multiply when the key bit is 1 and skips it for a 0. "
        "That means the list of operations the chip runs depends on the key bits. "
        "Every operation draws power so each one shows up as a block in the trace.",
    ],
    "level3": [
        "Averaging many traces cancels the random noise while the real pattern stays. "
        "The SNR compares the size of the signal with the noise, and in one trace it is so low that the noise hides the blocks. "
        "After averaging, a 1 bit is a square followed by a multiply, so the key can be read.",
        "When you average a large number of traces, the random noise cancels out and the blocks appear. "
        "In a single trace the noise is as big as the signal and hides the blocks. "
        "By the Hamming weight model the blocks follow the data, which is identical every run, so they stay after averaging.",
        "The noise shrinks with the square root of the number of traces, so it is halved. "
        "Averaging reduces the random noise but keeps the repeating signal. "
        "With a handful of traces the noise is still larger than the blocks of the signal.",
        "The SNR compares how big the signal is with how big the noise is. "
        "Averaging many traces reduces the random noise. "
        "The signal repeats in every trace, so it stays the same size and the SNR goes up.",
        "The leakage model says the height of each block follows the Hamming weight of the data, not the key bit. "
        "A 1 bit adds a multiply, so its segment is longer than a 0 bit. "
        "Averaging cancels the random noise so the segment lengths can be read.",
    ],
}


def dev_cycle_button(parent, screen, level_id, fonts, bg=None):
    """DEVELOPER MODE only: a button under the question that steps through the
    level's whole pool, so every question can be checked. `screen` needs
    .q_index, .question, .q_lbl and .save."""
    from retro import RetroButton
    pool = POOLS[level_id]

    def label():
        return "DEV: NEXT QUESTION  (%d / %d)" % (screen.q_index + 1, len(pool))

    def step():
        screen.q_index = (screen.q_index + 1) % len(pool)
        screen.question = pool[screen.q_index]
        flags = screen.save.data["flags"]
        flags.setdefault("q_held", {})["sa_" + level_id] = screen.q_index
        flags.setdefault("q_last", {})["sa_" + level_id] = screen.q_index
        screen.save.save()
        screen.q_lbl.config(text=screen.question["question"])
        btn.config(text=label())

    btn = RetroButton(parent, label(), step, kind="bad", font=fonts["small"])
    btn.pack(anchor="w", pady=(6, 0))
    return btn
