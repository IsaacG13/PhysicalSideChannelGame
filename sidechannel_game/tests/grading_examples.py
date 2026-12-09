"""
grading_examples.py -- example answers for the short-response grader.

selftest.py checks that every CORRECT answer here gets full marks, every
WRONG one misses at least one rubric point, and every JUNK answer gets 0.
When you change a question or the patterns in question_pools.py, run
    python tests/selftest.py
and add the answers your students actually write to CORRECT, so the grader
keeps accepting them. The lists follow the order of the questions in
question_pools.py (5 per level).
"""

CORRECT = {'level1': [['Every time the key has a 1 bit the chip has to do an extra '
             'multiplication step, which takes more time. So a longer total run time '
             "means more 1's in the key. But the timing doesn't tell you the order of "
             'the bits, only how many there are.',
             'When a bit is one, the algorithm multiplies as well as squaring, so ones '
             'make the run slower. By measuring the average time you can count the '
             "ones. You can't find out which positions they're in though.",
             '1 bits cause an extra multiply operation so the total execution time '
             'goes up with each 1. That lets you calculate the hamming weight of the '
             "key. Timing can't reveal where the 1s are located because every bit "
             'position adds the same amount of time.',
             'Squaring happens for every bit but multiplying only happens if the bit '
             'is a 1. More multiplies means the program runs for longer, so the run '
             'time reveals the total number of ones. It does not tell you which bits '
             'they are.'],
            ['A single run is affected by random noise/jitter so it might be too fast '
             'or too slow. If you take the mean of lots of runs the random errors '
             'average out. The average then tells you how many bits in the key are 1.',
             'Each measurement varies a bit because of clock jitter. Averaging many '
             'measurements reduces that variation so the mean is accurate. From the '
             'mean you can work out the number of ones in the key.',
             "One run isn't reliable since the time changes randomly from run to run. "
             'Taking the average over many runs makes the randomness cancel out. The '
             'average time reveals the count of 1 bits.',
             'Jitter makes every single timing slightly different, so one reading '
             'could be off. When I averaged a lot of runs the random jitter balanced '
             'out. With an accurate mean I could figure out the number of 1 bits.'],
            ['Every 1 bit adds a multiplication which takes extra time. I took the '
             'mean time and subtracted 16 times the square time since every bit gets '
             'squared. Then I divided the remaining time by the multiply time to get '
             'the number of ones.',
             'Because 1 bits make the lock do a multiply, each one adds t_M to the '
             'time. I removed the time for the 16 squares from the average, and the '
             'leftover divided by t_M is how many 1 bits there are.',
             'Mean minus 16*t_S gives the time spent on multiplies, and dividing that '
             'by t_M gives the number of multiplies. That equals the number of 1 bits '
             'since a multiply only happens for a 1.',
             'A 1 bit means one more multiply, adding t_M. I subtracted 16 x t_S for '
             'the squares from the average time. The remainder divided by t_M was the '
             'count of ones.'],
            ["No, the timing attack couldn't tell them apart. Both keys have the same "
             'number of ones so they take the same amount of time. Timing only reveals '
             'how many 1s there are, not their positions.',
             'They would look identical because each key does 16 squares and 6 '
             "multiplies, so the total time is equal. The position of the bits doesn't "
             "change the time. So you can't distinguish them.",
             'No. The execution time depends only on the hamming weight. Since both '
             'have weight 6 the runtimes are the same, and timing gives no information '
             'about which bits are set.',
             "The attack can't separate them. Both keys need six multiplies so their "
             'timings are the same. Timing can only count the 1 bits and cannot show '
             'where they are.'],
            ['The leak happens because the multiply only runs when the bit is 1, so '
             'the run time depends on the key. The designer could make the code '
             'multiply on every bit and just throw away the result when the bit is 0. '
             'That way every key takes the same time.',
             'The cause is the conditional multiplication for 1 bits. A fix is '
             'square-and-multiply-always, doing a dummy multiply for 0 bits so the '
             'runtime is constant no matter the key.',
             'Timing leaks because 1 bits trigger an extra operation. Make the '
             'algorithm constant time by always performing the multiplication for each '
             'bit. Then the time is identical for all keys.',
             'Because the chip only multiplies for 1 bits, the time depends on the '
             'key. If the code did a multiply for every bit, even the zeros, the time '
             'would always be the same.']],
 'level2': [['A 0 bit only has one short block (the square) but a 1 bit has a square '
             'followed by a longer multiply block. So I looked at whether each segment '
             'had one block or two. The height of the blocks depends on the hamming '
             'weight of the data being processed, not on the key.',
             '1 bits had an extra, wider block after the square because of the '
             'multiplication. Zeros were just a single square. How tall a block is '
             'depends on how many 1s are in the number the chip is working on.',
             'I could tell a 1 because the segment was longer - it had the S and the '
             'M. A 0 was just S. The block height is determined by the hamming weight '
             'of the operand.',
             'Each 1 bit showed a short block followed by a longer one, while a 0 bit '
             'only had the short block. The heights of the blocks change with the '
             'hamming weight of the values being computed.'],
            ['The power trace shows each operation one after another, so you can see '
             "every bit's operations in order. When a bit is 1 there is an extra "
             'multiply block so you can read each bit individually. Timing only gives '
             'the total time which just tells you the number of ones.',
             'Unlike timing, the trace shows the sequence of squares and multiplies. A '
             '1 bit adds a multiply so you can see exactly which bits are 1. The total '
             'time only adds up all the operations, giving just a count.',
             'A trace lets you see every individual operation in time order, so each '
             'key bit shows up separately. 1 bits have an S followed by M. In level 1 '
             'the total time summed everything so it only gave the count of ones.',
             'The trace shows the operations in the order they happen, so each bit can '
             'be seen separately. A 1 bit has a multiply after the square. The total '
             'time just added all of them up, which only gave the count.'],
            ['A block is tall when the data being processed has a high hamming weight '
             '(lots of 1s in the word). The height has nothing to do with the key bit. '
             'You read the key from the length of the segments because a multiply '
             'makes the segment longer.',
             'Taller blocks are caused by the current drawn when processing data with '
             "more ones in it. Height doesn't tell you whether the bit is 0 or 1. "
             'Instead a 1 bit has an extra multiply so its segment is wider.',
             'The power drawn depends on the hamming weight of the operand so blocks '
             "vary in height. That doesn't depend on the key bit. The key is in how "
             'long each segment lasts since 1 bits add a multiplication.',
             'Block height comes from the hamming weight of the data, meaning how many '
             "ones it has. It doesn't show whether the key bit is a 1. The key comes "
             'from the length since multiplies make segments longer.'],
            ['I started at the left of the trace with bit 15 and went through each '
             'segment in order. If a segment had a square followed by a longer '
             'multiply block it was a 1. If it only had the square it was a 0.',
             'Going from left to right, every segment starts with an S block. A long '
             'segment with S then M means 1, and a short one with only S means 0. I '
             'repeated that for all 16 bits.',
             "Short segment = 0 because it's just a square. Long segment = 1 because "
             "it's a square plus a multiply. I read them in order starting from the "
             'most significant bit.',
             'I read the trace from left to right starting with the first bit. A long '
             'segment, a square plus a multiply, is a 1. A short segment that is only '
             'a square is a 0.'],
            ['The lock only does the multiply when the key bit is 1. That means which '
             'operations run depends on the key. Each operation draws power and shows '
             'up as a block in the trace, so you can see the key.',
             'The code has an if statement: multiply only if the bit is 1. So the '
             'sequence of operations is determined by the key bits. Since every '
             'operation consumes current, it appears in the power trace as a block.',
             'Square-and-multiply is key dependent because a 1 bit triggers a '
             'multiplication. The operations performed change with the key. Each '
             'operation shows up as a separate shape in the power measurement.',
             'The lock multiplies only when the key bit is 1, so the operations depend '
             'on the key. Every operation uses power, so each one appears as a block '
             'on the trace.']],
 'level3': [['The noise is random, so when you average many traces it cancels out, but '
             'the signal is the same every time so it stays. The SNR compares the '
             'size of the signal with the size of the noise, and one trace has a low '
             'SNR. Then a 1 bit shows as a square followed by a multiply.',
             'Averaging reduces the random noise by about the square root of the '
             'number of traces. The signal to noise ratio tells you how big the signal '
             'is next to the noise; in a single trace the noise hides the blocks. Once '
             'it is clear, a 1 bit has an extra multiply after the square.',
             'Since the noise is random, averaging lots of traces makes it smaller '
             'while the real pattern stays put. SNR is the signal size divided by the '
             'noise size. After averaging, the multiply blocks show which bits are 1.',
             "Random noise averages away over many traces while the lock's signal "
             'stays the same. A low SNR means the noise is about as large as the '
             'signal. With enough traces each 1 bit shows a square and a multiply, '
             'so the key can be read.'],
            ["In one trace the noise is about as big as the signal so you can't see "
             'the blocks. Averaging many traces cancels the random noise. With the '
             'Hamming weight model each block follows the data, and the data is the '
             'same every run so the signal stays after averaging.',
             'A single trace is too noisy - the noise hides the pattern of blocks. '
             'Averaging lots of traces makes the random noise cancel out. The leakage '
             'model says the heights follow the hamming weight of the values the lock '
             'works on, which repeat identically each time.',
             'The noise level is comparable to the signal, which buries the blocks. '
             'Because the noise is random it averages out over many traces. The block '
             'heights depend on the data being processed, and that data is identical '
             'every run, so the signal remains.',
             'A single trace has so much noise that it hides the signal. Averaging '
             'traces cancels the noise because it is random. The power follows the '
             'hamming weight of the data, which is the same every time, so it stays.'],
            ['The noise gets cut in half, because noise goes down with the square root '
             'of the number of traces. Averaging reduces random noise but the signal '
             'stays. With only a few traces the noise is still bigger than the blocks.',
             'Four times as many traces halves the noise (1/sqrt(N)). The averaging '
             "cancels out random fluctuations. A handful of traces isn't enough "
             'because the remaining noise still hides the signal.',
             'The noise drops by a factor of 2. Averaging makes random noise shrink '
             "while the repeating pattern stays. With few traces there's still too "
             'much noise compared to the signal to see the key.',
             'The noise halves since it falls with the square root of N. Averaging '
             'cancels the random noise. A few traces still leave noise bigger than the '
             'signal.'],
            ['The SNR compares the size of the signal with the size of the noise. '
             'Averaging many traces cancels the random noise. The signal repeats '
             'exactly in every trace so it stays the same size, and the SNR goes up.',
             'Signal to noise ratio is how big the useful signal is next to the noise. '
             'When you average traces the noise shrinks like 1/sqrt(N). The blocks are '
             'identical every run, so they keep their size and the SNR improves.',
             'It is the ratio of the signal (the blocks) to the noise. Averaging '
             'reduces the noise because it is random. The pattern is the same every '
             'time, so the signal stays while the noise falls.',
             'SNR measures the signal against the noise. Averaging lots of traces '
             'makes the random noise smaller. The lock repeats the same operations '
             'every run, so the signal does not shrink and the ratio rises.'],
            ['The leakage model says each height follows the Hamming weight of the '
             'data being processed, not the key bit. A 1 bit adds a multiply, so its '
             'segment is longer. Averaging cancels the random noise so the lengths can '
             'be read.',
             'The block heights follow the hamming weight of the data. The key is in '
             'the length: a multiply makes a 1 bit segment longer than a 0 bit. '
             'Averaging many traces removes the noise.',
             'In the Hamming weight model the height depends on the number of 1s in '
             'the value being worked on. You read the bits from the duration of each '
             'segment, since a 1 bit has an extra multiply. Averaging makes the random '
             'noise cancel out so the segments become clear.',
             'The heights come from the data the chip is processing, through its '
             'hamming weight. Segments with a multiply are longer, and those are the '
             '1 bits. Averaging reduces the noise until you can see the segment '
             'lengths.']]}

# (level, question number) -> an answer with a mistake in it
WRONG = {('level1', 1): 'A multiply happens when a bit is 1, so the time tells you exactly '
                'which bits of the key are 1 and where they are.',
 ('level1', 4): 'Yes, the timing attack can tell them apart because the ones are in '
                'different places in each key.',
 ('level2', 3): 'Taller blocks mean that the key bit is a 1 and shorter blocks mean '
                'the key bit is a 0.',
 ('level3', 1): 'Averaging traces makes the signal bigger while the noise stays the '
                'same, so you can read the key.',
 ('level3', 3): 'If you average four times as many traces the noise gets four times '
                'bigger, which makes it harder to read the key.'}

# should score nothing on any question
JUNK = ["I don't know, I just guessed the number until it was right and it worked out for me.",
 'multiply one time count where not noise average cancel always same bit height '
 'hamming weight long',
 'The lock is secure because the math is very strong and nobody can break it with any '
 'attack at all.',
 'I used the graph and looked at it for a while and then typed in my answer and '
 'pressed submit.']
