"""
intro_content.py -- the text of the Introduction level. EDIT THIS FILE to
change what players read; no other code needs to change.

Each page is a dictionary. There are two kinds:

  A reading page:
      {"title": "SOME TITLE",
       "text": ["First paragraph.", "Second paragraph with a **highlighted term**."],
       "figure": "square_multiply",
       "note": "An optional small tip shown under the text."}

  A true/false check page. "tf" is a POOL (a list) of questions: each time the
  level is played ONE of them is picked at random, never the same one as the
  player got last time on that page. (A single dict also works: no pool.)
      {"title": "CHECK YOURSELF",
       "tf": [{"statement": "A sentence the player judges.",
               "answer": False,                       # the correct answer
               "explanation": "Shown after they answer."},
              {...}, {...}, {...}]}

Notes
  * Wrap a phrase in **double asterisks** to highlight it as a key term.
  * "figure" is optional. It can be the name of a built-in drawing (see
    FIGURES at the bottom of screens/screen_intro.py: padlock, leak, square_multiply,
    hamming, trace, models, challenges) OR the path of your own picture, e.g. "assets/my_figure.png"
    (PNG or GIF, roughly 560 x 340 pixels works best). Put the file in a folder
    called assets next to the game files.
"""

PAGES = [
    {
        "title": "UNDERSTANDING PHYSICAL SIDE CHANNELS",
        "text": [
            "Smart locks, bank cards and phones all keep a secret **key** inside a "
            "tiny chip. The math that protects the key can be practically unbreakable.",
            "Although, a chip is a physical object. Every calculation, computation, and "
            "signal sent takes time and draws power. An attacker with access to a "
            "leaking chip can easily measure both.",
            "**Physical side channel security** is about making sure the device itself "
            "does not physically leak its secret away, not only the software running "
            "on it.",
            "The purpose of this game is to introduce you to very fundamental concepts "
            "surrounding physical side channel attacks, how certain types work, and how "
            "to analyze a leaking chip under specific conditions.",
        ],
        "note": "TIP: press Esc while in a level to open the audio menu.",
        "figure": "padlock",
    },
    {
        "title": "SIDE CHANNELS AND LEAKAGE",
        "text": [
            "A **side channel** is any unintended signal a device gives off while it "
            "works: how long it takes, how much power it draws, the radio noise it "
            "emits. Even temperature.",
            "**Leakage** means that a signal depends on the secret. If a key bit changes "
            "what the chip does, the measurement changes too. An attacker can detect and "
            "analyze this leakage to read secret bits from the measurement.",
            "In this game you play the attacker. You never see the key or the code, "
            "only measurements. Your job is to analyze signal leakage and derive "
            "information about the chip.",
        ],
        "figure": "leak",
    },
    {
        "title": "CHECK YOURSELF",
        "tf": [     # section 1: side channels and leakage
            {"statement": "A side channel is an unintended signal, such as time or power, "
                          "that a device gives off while it works.",
             "answer": True,
             "explanation": "A side channel is an unintended signal, caused by the "
                            "physical activity of a device, that can leak secrets.",
             "explanation_wrong": "Time and power are physical signals that can be "
                                  "measured as a device works."},
            {"statement": "A side-channel attacker needs to see the key or the program "
                          "code to recover the key.",
             "answer": False,
             "explanation": "Measurements of side channels can leak secret information.",
             "explanation_wrong": "Measurements are enough: the attacker only watches time, "
                                  "power or emissions."},
            {"statement": "A measurement leaks only if it depends on the secret.",
             "answer": True,
             "explanation": "If the measurement looks the same for every key, there is "
                            "nothing to learn from it."},
            {"statement": "Side channels are a software bug, so they can't happen on a "
                          "chip running correct code.",
             "answer": False,
             "explanation": "They come from physics: correct code still takes time and "
                            "draws power, and both can depend on the key."},
        ],
    },
    {
        "title": "THE TARGET: A SMART LOCK",
        "text": [
            "The smart lock uses its secret 16-bit key in **modular exponentiation**. "
            "It scans the key one bit at a time, from the top bit down.",
            "For every key bit it **squares** (S) its running result; if the bit is a 1 "
            "it also **multiplies** (M). A 0 bit is just S, a 1 bit is S followed by M.",
            "The work performed by the chip depends on the bits of the key. A 1 bit "
            "costs extra time, which means a key with more 1 bits takes longer to run.",
            "The challenges in this game are all seeded, meaning the secret key is "
            "randomized, which causes the work performed by the chip to change "
            "accordingly.",
        ],
        "figure": "square_multiply",
    },
    {
        "title": "CHECK YOURSELF",
        "tf": [     # section 2: physical side channels, square-and-multiply
            {"statement": "A multiply happens on every key bit.",
             "answer": False,
             "explanation": "The multiply happens only when the key bit is 1."},
            {"statement": "For every key bit, the lock starts with a square.",
             "answer": True,
             "explanation": "Every bit costs a square (S); a 1 bit adds a multiply (M)."},
            {"statement": "If the math of a cipher is unbreakable, the chip running it "
                          "cannot leak the key.",
             "answer": False,
             "explanation": "Strong encryption on leaking hardware is still vulnerable: "
                            "the physics of the chip can give the key away."},
            {"statement": "A key with more 1 bits takes longer for the lock to process.",
             "answer": True,
             "explanation": "Every 1 bit adds a multiply, and every multiply costs time."},
        ],
    },
    {
        "title": "WHAT IS A LEAKAGE MODEL?",
        "text": [
            "A **leakage model** is the attacker's rule for how the data inside a chip "
            "turns into something measurable. It answers the question: if the chip is "
            "working on value X, what should the measurement look like?",
            "Leakage is a byproduct of how chips are built. Every bit is stored "
            "as a voltage, and storing or changing a 1 means charging a tiny capacitor, "
            "which pulls current from the supply. The more 1 bits, or bits that change, "
            "the more current is drawn.",
            "The two most common fundamental models are the **Hamming weight** model "
            "(power follows the number "
            "of 1 bits in a value) and the **Hamming distance** model (power follows the "
            "number of bits that flip when one value replaces another).",
        ],
        "figure": "models",
    },
    {
        "title": "THE LEAKAGE MODEL IN THIS GAME",
        "text": [
            "This game assumes the **Hamming weight** model. Every "
            "operation draws supply current. You will be shown various graphs in this "
            "game. For rectangular graphs the height of a block is proportional to the "
            "number of 1 bits in the 32-bit word being processed.",
            "Random 32-bit words have an average Hamming weight of 16, so a typical "
            "block is about 16 units tall, and the height jumps around with the data.",
            "A model also tells you what does NOT leak. The height depends on the "
            "overall number of 1 bits, not the key bit being processed. So you will read "
            "the key from something else: the length of each block on the "
            "oscilloscope-style plot.",
        ],
        "figure": "hamming",
    },
    {
        "title": "CHECK YOURSELF",
        "tf": [     # section 3: leakage models
            {"statement": "The Hamming weight of a word is the number of 1 bits in it.",
             "answer": True,
             "explanation": "For example 1011 has a Hamming weight of 3."},
            {"statement": "A leakage model describes how the data a chip processes "
                          "affects what an attacker can measure.",
             "answer": True,
             "explanation": "It links the values inside the chip to the time or power "
                            "you observe."},
            {"statement": "In the Hamming weight model, a word with more 1 bits draws "
                          "less power.",
             "answer": False,
             "explanation": "More 1 bits means more charged bits, so more power."},
            {"statement": "The Hamming distance model counts the bits that flip when one "
                          "value replaces another.",
             "answer": True,
             "explanation": "Hamming weight counts the 1s in a value; Hamming distance "
                            "counts the bits that change between two values."},
        ],
    },
    {
        "title": "TIMING, SPA AND SNR",
        "text": [
            "This game involves three analysis challenges: one on timing analysis, one "
            "on SPA, and one on SNR.",
            "**Timing analysis** reads the secret from how long the chip takes. Every 1 "
            "bit adds a multiply, so a longer run means more 1 bits in the key.",
            "**Simple power analysis (SPA)** reads the secret directly from the shape "
            "of a power trace. A long block (S then M) means a 1 bit. A short block "
            "(S alone) means a 0 bit.",
            "**Signal-to-noise ratio (SNR)** compares the size of the useful signal "
            "with the size of the noise (signal size ÷ noise size). With a high SNR the "
            "pattern is easy to read. With a low SNR it is buried, and you need extra "
            "tricks to dig it out.",
            "The main trick is **averaging**: averaging N traces shrinks random noise by "
            "about √N while the repeating signal stays, so the SNR grows by √N. Four "
            "times the traces doubles the SNR.",
        ],
        "figure": "challenges",
    },
    {
        "title": "CHECK YOURSELF",
        "tf": [     # section 4: SPA, SNR
            {"statement": "Simple power analysis can sometimes recover a key from a "
                          "single trace.",
             "answer": True,
             "explanation": "If the operations are visibly different, one trace can be "
                            "enough."},
            {"statement": "In this game, a taller block in the power trace means the key "
                          "bit is 1.",
             "answer": False,
             "explanation": "Block height follows the Hamming weight of the DATA. The key "
                            "bit shows up in the length: S alone or S then M."},
            {"statement": "With a low signal-to-noise ratio, the pattern in a single trace "
                          "is easy to read.",
             "answer": False,
             "explanation": "Low SNR means the noise buries the signal, so you need extra "
                            "tricks such as averaging."},
            {"statement": "SPA reads a 0 bit from a short block (a square on its own).",
             "answer": True,
             "explanation": "S alone is a 0; S followed by M is a 1."},
        ],
    },
]
