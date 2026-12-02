"""
Python vs Rust vs C++ vs CUDA on the same workloads, with correctness cross-checks.

    python bench/languages.py            # builds native/ binaries if missing

W1  evaluate random 7-card hands (throughput). All implementations must return the same
    scores; Python ones are checked on a subset against the official engine's ordering.
W2  one decision's Monte Carlo: equity of AA vs k random hands, 100k trials (latency).
W3  bulk Monte Carlo throughput (trials/s) — what self-play training needs.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "legacy" / "rangeev"))
sys.path.insert(0, str(ROOT / "legacy" / "v2"))

import apex_core  # noqa: E402
from arena.official import Card, PokerEngine, Suit  # noqa: E402

N = 10_000_000
SUITS = [Suit.HEARTS, Suit.DIAMONDS, Suit.CLUBS, Suit.SPADES]


def make_hands(n, seed=1):
    rng = np.random.default_rng(seed)
    keys = rng.random((n, 52), dtype=np.float32)
    return np.argpartition(keys, 7, axis=1)[:, :7].astype(np.uint8)


def timed(fn, *args):
    t = time.perf_counter()
    out = fn(*args)
    return out, time.perf_counter() - t


def build():
    native = ROOT / "native"
    if not (native / "bench_cpp").exists():
        subprocess.run(["g++", "-O3", "-march=native", "-fopenmp", "-o", "bench_cpp", "bench_cpp.cpp"], cwd=native, check=True)
    if not (native / "bench_cuda").exists():
        subprocess.run(["nvcc", "-O3", "-arch=native", "-o", "bench_cuda", "bench_cuda.cu"], cwd=native, check=True)


def main():
    build()
    work = ROOT / "results" / "raw"
    work.mkdir(parents=True, exist_ok=True)
    hands = make_hands(N)
    hands.tofile(work / "hands.bin")
    rows = []

    # ---- Rust (via Python bindings; includes the numpy -> Vec copy)
    rust_scores, dt = timed(apex_core.eval_batch, hands)
    rows.append(("W1 eval 7-card", "Rust (PyO3 batch call, 1 thread)", f"{N / dt / 1e6:.1f} M hands/s"))

    # ---- Python: official engine (ground truth), RangeEV tables, treys
    sub = hands[:20000]
    def official(sub):
        return [PokerEngine.evaluate_best_hand([Card((int(c) >> 2) + 2, SUITS[int(c) & 3]) for c in h]) for h in sub]
    off, dt = timed(official, sub)
    rows.append(("W1 eval 7-card", "Python official engine (21 subsets)", f"{len(sub) / dt / 1e6:.3f} M hands/s"))
    packed = [((int(cat) << 20) | sum(int(k) << (16 - 4 * i) for i, k in enumerate(kick))) for cat, kick in off]
    assert np.array_equal(np.array(packed, dtype=np.uint32), rust_scores[:20000]), "Rust != official engine"

    from rangeev.evaluator import evaluate_with, prepare_board
    sub = hands[:300000]
    def rangeev(sub):
        return [evaluate_with(prepare_board(h[2:].tolist()), int(h[0]), int(h[1])) for h in sub]
    rv, dt = timed(rangeev, sub)
    rows.append(("W1 eval 7-card", "Python RangeEV lookup tables", f"{len(sub) / dt / 1e6:.3f} M hands/s"))
    assert np.array_equal(np.array(rv, dtype=np.uint32), rust_scores[:300000]), "Rust != RangeEV"

    from bot.cards import to_treys
    from treys import Evaluator
    ev = Evaluator()
    sub = hands[:300000]
    tr = [[to_treys(int(c)) for c in h] for h in sub]
    def treys_eval(tr):
        return [ev.evaluate(h[2:], h[:2]) for h in tr]
    _, dt = timed(treys_eval, tr)
    rows.append(("W1 eval 7-card", "Python treys (team bots)", f"{len(sub) / dt / 1e6:.3f} M hands/s"))

    # ---- C++ and CUDA binaries
    for name in ("bench_cpp", "bench_cuda"):
        out = subprocess.run([str(ROOT / "native" / name), str(work / "hands.bin"), str(work / f"{name}.bin")],
                             capture_output=True, text=True, check=True).stdout
        print(out)
        scores = np.fromfile(work / f"{name}.bin", dtype=np.uint32)
        assert np.array_equal(scores, rust_scores), f"{name} scores differ from Rust"
        rows.append(("W1 eval 7-card", f"{name}: identical scores on all {N // 1_000_000}M hands", "OK"))
        for line in out.splitlines():
            rows.append(("native", name, line.strip()))

    # ---- W2/W3 Monte Carlo
    for k in (1, 5):
        eq, dt = timed(apex_core.equity_vs_random, [48, 49], [], k, 100000, 1)
        rows.append((f"W2 AA vs {k}, 100k trials", "Rust (PyO3, 1 thread)", f"{dt * 1e3:.1f} ms (eq {eq:.4f})"))
        weights = np.ones((k, 1326), dtype=np.float32)
        _, dt = timed(apex_core.simulate, [48, 49], [], weights, 100000, 1, 1)
        rows.append((f"W2 AA vs {k}, 100k trials", "Rust range-weighted simulate, 1 thread", f"{dt * 1e3:.1f} ms"))
        _, dt = timed(apex_core.simulate, [48, 49], [], weights, 100000, 1, 8)
        rows.append((f"W2 AA vs {k}, 100k trials", "Rust range-weighted simulate, 8 threads", f"{dt * 1e3:.1f} ms"))

        from bot.equity import monte_carlo_equity
        _, dt = timed(monte_carlo_equity, [48, 49], [], k, 5000)
        rows.append((f"W2 AA vs {k}, 100k trials", "Python treys (team v1), measured on 5k", f"{dt * 20 * 1e3:.0f} ms (x20)"))
        import random as pyrandom
        from rangeev.equity import simulate as rv_sim
        from rangeev.ranges import full_range
        _, dt = timed(rv_sim, [48, 49], [], [full_range([48, 49])] * k, 5000, pyrandom.Random(1))
        rows.append((f"W2 AA vs {k}, 100k trials", "Python RangeEV weighted sim, measured on 5k", f"{dt * 20 * 1e3:.0f} ms (x20)"))

    print("\n| workload | implementation | result |\n|---|---|---|")
    for r in rows:
        print(f"| {r[0]} | {r[1]} | {r[2]} |")


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", str(os.cpu_count()))
    main()
