"""
selftest.py -- check that the difficulty settings in config.py do what you
think they do, WITHOUT launching the GUI.

    python tests/selftest.py

It simulates many students (many random seeds) and reports:
  * Level 1: how often rounding the mean timing gives the right 1-bit count,
    using game_with_hints.TimingSimulator -- exactly what players get
  * Level 2: how often a simple automatic decoder reads the key from ONE trace
  * Level 3: how often it reads the key from the average of N traces
  * Protected device: the same decoder should do no better than chance
  * Question pools: every short-answer question has a full-marks sample
    answer, the examples in grading_examples.py are graded as expected, and
    every true/false page has a pool of 4 questions

The decoder here is a testing tool, not part of the game.
"""

import os
import sys

# Run from anywhere: python tests/selftest.py
_GAME_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _folder in ("engine", "content", "screens", "tests"):
    sys.path.insert(0, os.path.join(_GAME_DIR, _folder))

import numpy as np

import config as cfg
import game_with_hints as g
import sim

STUDENTS = 300          # number of random targets to try; raise for smoother numbers


def level1_success(n_runs: int) -> float:
    """Share of students whose rounded mean over n_runs gives the right count.
    Runs are collected in batches of at most MAX_RUNS, like in the game."""
    ok = 0
    for seed in range(STUDENTS):
        t = g.TimingSimulator(student_id=str(seed))
        times = []
        left = n_runs
        while left > 0:                       # batches of MIN_RUNS..MAX_RUNS
            n = min(max(left, g.MIN_RUNS), g.MAX_RUNS)
            times.extend(t.run_batch(n)[:left])
            left -= n
        k_est = (np.mean(times) - g.KEY_BITS * g.T_S_US) / g.T_M_US
        ok += round(k_est) == t.ones
    return ok / STUDENTS


def decode(trace: np.ndarray, amplitude: float = 16.0):
    """Matched-filter decoder that knows the block layout. After each squaring
    it asks: do the next M samples look like a multiply block, or like
    'gap then next squaring'? Picks whichever fits better."""
    s, m, g = cfg.SAMPLES_PER_S, cfg.SAMPLES_PER_M, cfg.GAP_SAMPLES
    pos, bits = cfg.PAD_SAMPLES, []
    # Zero-pad so the last windows can't run off the end of the trace
    # (also protects against position drift after a decoding error).
    trace = np.concatenate([trace, np.zeros(cfg.KEY_BITS * (s + m + g))])
    for i in range(cfg.KEY_BITS):
        win = trace[pos + s: pos + s + m]
        last = i == cfg.KEY_BITS - 1
        tmpl_multiply = np.full(m, amplitude)
        tmpl_no_multiply = np.concatenate(
            [np.zeros(g), np.full(m - g, 0.0 if last else amplitude)])
        bit = int(np.sum((win - tmpl_multiply) ** 2)
                  < np.sum((win - tmpl_no_multiply) ** 2))
        bits.append(bit)
        pos += s + (m if bit else 0) + g
    return bits


def trace_success(sigma: float, n_traces: int, protected: bool = False) -> float:
    ok = 0
    for seed in range(STUDENTS):
        t = sim.Target(seed)
        avg = np.mean([t.acquire_trace(sigma, protected) for _ in range(n_traces)],
                      axis=0)
        ok += decode(avg) == t.key_bits
    return ok / STUDENTS


def check_question_pools():
    """Sanity-check question_pools.py, intro_content.py and review_content.py."""
    import intro_content
    import question_pools as qp
    import review_content
    problems = []
    for lid, pool in qp.POOLS.items():
        if len(pool) != 5:
            problems.append("%s: %d short-answer questions (expected 5)" % (lid, len(pool)))
        for i, (q, sample) in enumerate(zip(pool, qp.SAMPLES[lid]), 1):
            if qp.max_points(q) != 7:
                problems.append("%s question %d is worth %d points, not 7"
                                % (lid, i, qp.max_points(q)))
            got = sum(q["points"][rid] for rid, met, _, _ in qp.score(q, sample) if met)
            if got != qp.max_points(q):
                problems.append("%s question %d: sample answer scores %d / %d"
                                % (lid, i, got, qp.max_points(q)))
            if not q.get("explanation") or not all(isinstance(t, str) and t
                                                   for t in q["explanation"]):
                problems.append("%s question %d has no explanation" % (lid, i))
            if any(met for _, met, _, _ in qp.score(q, "I am not sure about this one, "
                                                       "it is a very hard question.")):
                problems.append("%s question %d: a blank answer scores points" % (lid, i))
    for lid, pool in qp.POOLS.items():       # leakage models: in 2-3 of the 5
        n = sum(any("hw" in need.split("|") for _, needs, _, _ in q["rubric"]
                    for need in needs) for q in pool)
        if not 2 <= n <= 3:
            problems.append("%s: %d questions use the leakage model (want 2-3)" % (lid, n))
    import grading_examples as ex
    for lid, per_question in ex.CORRECT.items():
        for i, answers in enumerate(per_question):
            q = qp.POOLS[lid][i]
            for ans in answers:
                got = sum(q["points"][rid] for rid, met, _, _ in qp.score(q, ans) if met)
                if got != qp.max_points(q):
                    problems.append("%s question %d: correct example scores %d / %d: %s..."
                                    % (lid, i + 1, got, qp.max_points(q), ans[:50]))
    for (lid, n), ans in ex.WRONG.items():
        q = qp.POOLS[lid][n - 1]
        got = sum(q["points"][rid] for rid, met, _, _ in qp.score(q, ans) if met)
        if got >= qp.max_points(q):
            problems.append("%s question %d: wrong example gets full marks" % (lid, n))
    for lid, pool in qp.POOLS.items():
        for i, q in enumerate(pool, 1):
            for ans in ex.JUNK:
                if any(met for _, met, _, _ in qp.score(q, ans)):
                    problems.append("%s question %d: junk answer scores: %s..."
                                    % (lid, i, ans[:40]))
    for name, pages, slots in (("intro", intro_content.PAGES, 4),
                               ("review", review_content.PAGES, 6)):
        tf = [p["tf"] for p in pages if "tf" in p]
        if len(tf) != slots:
            problems.append("%s: %d true/false pages (expected %d)" % (name, len(tf), slots))
        for k, pool in enumerate(tf, 1):
            if not isinstance(pool, list) or len(pool) != 4:
                problems.append("%s true/false page %d: pool should hold 4 questions"
                                % (name, k))
        if name == "review" and not any(
                all("leakage" in (q["statement"] + q["explanation"]).lower()
                    or "hamming" in (q["statement"] + q["explanation"]).lower()
                    for q in pool) for pool in tf):
            problems.append("review: no true/false page is all about leakage models")
        import progress
        from screen_intro import TF_POINTS
        worth = sum(p.get("points", TF_POINTS) for p in pages if "tf" in p)
        if worth != progress.MAX_SCORES[name]:
            problems.append("%s: true/false points add up to %d, MAX_SCORES says %d"
                            % (name, worth, progress.MAX_SCORES[name]))
    return problems


if __name__ == "__main__":
    print("QUESTION POOLS")
    issues = check_question_pools()
    print("  all OK" if not issues else "\n".join("  PROBLEM: " + x for x in issues))
    print()
    print(f"({STUDENTS} simulated students per row)\n")

    print("LEVEL 1 - correct 1-bit count from rounding the mean timing")
    print(f"  (jitter = {cfg.L1_JITTER_SIGMA_IN_TM} x t_M, up to "
          f"{cfg.L1_MAX_BATCHES} batches of {cfg.L1_MIN_RUNS}-{cfg.L1_MAX_RUNS} runs)")
    for n in (1, 5, cfg.L1_MIN_RUNS, 35, cfg.L1_MAX_RUNS, 100, 200,
              cfg.L1_MAX_BATCHES * cfg.L1_MAX_RUNS):
        print(f"  {n:3d} runs: {level1_success(n):6.1%}")

    print(f"\nLEVEL 2 - full key from one trace (sigma = {cfg.L2_NOISE_SIGMA})")
    print(f"  1 trace : {trace_success(cfg.L2_NOISE_SIGMA, 1):6.1%}")

    print(f"\nLEVEL 3 - full key from averaged traces (sigma = {cfg.L3_NOISE_SIGMA})")
    for n in sorted({1, 5, 10, 20, 30, 45, 60, cfg.L3_MAX_TRACES}):
        print(f"  {n:3d} traces: {trace_success(cfg.L3_NOISE_SIGMA, n):6.1%}")

    print("\nPROTECTED device (should stay near 0% no matter how many traces)")
    for n in (1, 60, cfg.L3_MAX_TRACES):
        print(f"  {n:3d} traces: "
              f"{trace_success(cfg.L3_NOISE_SIGMA, n, protected=True):6.1%}")
