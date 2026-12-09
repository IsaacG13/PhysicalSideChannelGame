"""
review_content.py -- the text of the REVIEW level (the last level). EDIT THIS
FILE to change what players read; no other code needs to change.

Same format as intro_content.py: reading pages and true/false pages. Every
true/false page has a POOL of 4 questions; one is picked at random each time
the review is played, never the same one as last time on that page.

The six true/false pages are in order:
    questions 1-2  Level 1 (timing)
    question  3    Level 2 (simple power analysis)
    question  4    leakage models: every question in this pool is about them,
                   so each review run always asks one
    questions 5-6  Level 3 (noise, averaging and the protected lock)
6 pages x 4 questions = 24 questions in total. A page's "points" is what a
correct answer is worth: 1 point for the two Level 1 questions, 2 points for
the four Level 2 / 3 questions, 10 in total. 70% (7 points) passes the review.
"""

PAGES = [
    # ------------------------------------------------------------------ LEVEL 1
    {
        "title": "RECAP: LEVEL 1 - TIMING",
        "text": [
            "Every key bit costs one **square**. A 1 bit adds a **multiply**, so the "
            "total run time grows with the number of 1 bits.",
            "A single run is noisy (**jitter**), so you averaged many runs. Then: "
            "subtract the 16 squares and divide by one multiply time.",
            "Timing tells you **how many** key bits are 1, but not **where** they are.",
        ],
        "figure": "square_multiply",
    },
    {
        "title": "REVIEW 1 / 6  -  TIMING  -  1 POINT",
        "points": 1,
        "tf": [
            {"statement": "Total execution time can reveal which positions in the key "
                          "are 1.",
             "answer": False,
             "explanation": "The total time only gives the NUMBER of 1 bits, not where "
                            "they are."},
            {"statement": "Two keys with the same number of 1 bits take about the same "
                          "time to run.",
             "answer": True,
             "explanation": "Time depends only on how many multiplies happen, i.e. how "
                            "many bits are 1."},
            {"statement": "A single timing measurement is enough to count the 1 bits "
                          "reliably.",
             "answer": False,
             "explanation": "Jitter moves one run by about one multiply, so you average "
                            "many runs."},
            {"statement": "The timing leak exists because the multiply only happens "
                          "for 1 bits.",
             "answer": True,
             "explanation": "Key-dependent work means key-dependent time."},
        ],
    },
    {
        "title": "REVIEW 2 / 6  -  TIMING  -  1 POINT",
        "points": 1,
        "tf": [
            {"statement": "Averaging many runs makes the random jitter cancel out.",
             "answer": True,
             "explanation": "Jitter is random, so it averages away while the true time "
                            "stays."},
            {"statement": "To count the 1 bits, you subtract the time of the 16 squares "
                          "and divide by the time of one multiply.",
             "answer": True,
             "explanation": "What is left after the squares is made of multiplies only."},
            {"statement": "A key with more 1 bits runs faster.",
             "answer": False,
             "explanation": "Each 1 bit ADDS a multiply, so it runs slower."},
            {"statement": "The timing attack needs to see the lock's code or key to "
                          "work.",
             "answer": False,
             "explanation": "You only ever measured time from the outside."},
        ],
    },
    # ------------------------------------------------------------------ LEVEL 2
    {
        "title": "RECAP: LEVEL 2 - SPA",
        "text": [
            "A power trace shows every operation as a **block**, in order. A 0 bit is a "
            "square on its own; a 1 bit is a square followed by a longer multiply.",
            "So reading the segments left to right gives the **whole key**, top bit "
            "first: this is **simple power analysis (SPA)**.",
            "Block **height** follows the **Hamming weight** of the data being "
            "processed. It changes with the data, not with the key bit.",
        ],
        "figure": "hamming",
    },
    {
        "title": "REVIEW 3 / 6  -  SPA  -  2 POINTS",
        "points": 2,
        "tf": [
            {"statement": "In SPA, a segment with a square followed by a longer multiply "
                          "block is a 1 bit.",
             "answer": True,
             "explanation": "S then M = 1. A square on its own = 0."},
            {"statement": "The first segment of the trace is the top (most significant) "
                          "bit of the key.",
             "answer": True,
             "explanation": "The lock scans the key from the top bit down, so you read "
                            "left to right."},
            {"statement": "A single clean power trace can reveal every bit of the key.",
             "answer": True,
             "explanation": "Each bit's operations are visible in order, so the whole "
                            "key can be read."},
            {"statement": "A power trace shows less about the key than the total "
                          "execution time.",
             "answer": False,
             "explanation": "The trace shows each bit separately; the total time only "
                            "gives the count."},
        ],
    },
    {
        "title": "REVIEW 4 / 6  -  LEAKAGE MODEL  -  2 POINTS",
        "points": 2,
        "tf": [     # every question on this page is about leakage models
            {"statement": "The height of a block tells you whether that key bit is 1.",
             "answer": False,
             "explanation": "In the Hamming weight leakage model, height follows the data,"
                            " not the key bit. Read the length instead."},
            {"statement": "Higher Hamming weight data makes the chip draw more current.",
             "answer": True,
             "explanation": "That is the Hamming weight leakage model: more 1 bits in the "
                            "word being processed means a taller block."},
            {"statement": "A leakage model is the attacker's rule for how the data a chip "
                          "works on turns into something measurable.",
             "answer": True,
             "explanation": "It predicts what the time or power should look like for "
                            "each value inside the chip."},
            {"statement": "In Level 1, the lock's run time followed the positions of the "
                          "1 bits in the key.",
             "answer": False,
             "explanation": "Its timing leakage model follows the Hamming weight of the "
                            "key: only HOW MANY bits are 1, not where they are."},
        ],
    },
    # ------------------------------------------------------------------ LEVEL 3
    {
        "title": "RECAP: LEVEL 3 - NOISE AND PROTECTION",
        "text": [
            "With a noisy probe one trace is buried. The lock's signal repeats exactly, "
            "the noise doesn't, so **averaging** N traces shrinks the noise by about "
            "the **square root of N**.",
            "The **protected** lock uses **square-and-multiply-always**: it also "
            "multiplies on a 0 bit and throws the result away.",
            "Every bit then looks the same and takes the same time (**constant time**), "
            "so averaging, SPA and timing all learn nothing.",
        ],
        "figure": "trace",
    },
    {
        "title": "REVIEW 5 / 6  -  NOISE  -  2 POINTS",
        "points": 2,
        "tf": [
            {"statement": "Averaging 4 times as many traces roughly halves the noise.",
             "answer": True,
             "explanation": "Noise shrinks with the square root of the number of traces."},
            {"statement": "Averaging works because the noise is the same in every "
                          "trace.",
             "answer": False,
             "explanation": "The SIGNAL is the same every time; the noise is random, so "
                            "it cancels."},
            {"statement": "With a low signal-to-noise ratio, one trace can be too noisy "
                          "to read the key.",
             "answer": True,
             "explanation": "That is why Level 3 needed many traces averaged together."},
            {"statement": "Averaging traces makes the signal from the lock disappear.",
             "answer": False,
             "explanation": "The repeating signal stays; only the random noise shrinks."},
        ],
    },
    {
        "title": "REVIEW 6 / 6  -  PROTECTION  -  2 POINTS",
        "points": 2,
        "tf": [
            {"statement": "Averaging many traces defeats square-and-multiply-always.",
             "answer": False,
             "explanation": "Every bit shows the same S+M pattern, so there is nothing "
                            "key-dependent to average out."},
            {"statement": "Square-and-multiply-always also performs a multiply on 0 "
                          "bits.",
             "answer": True,
             "explanation": "It does a dummy multiply and throws the result away."},
            {"statement": "The protected lock takes the same time for every key, so the "
                          "timing attack fails too.",
             "answer": True,
             "explanation": "It is constant time: every bit costs a square and a "
                            "multiply."},
            {"statement": "The protected lock is faster than the standard lock.",
             "answer": False,
             "explanation": "It does extra (dummy) work, so it is slower - the price of "
                            "security."},
        ],
    },
]
