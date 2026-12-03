"""
E17: train the bluff read (how much an opponent's bet or raise says about his cards) by playing.

The tracker narrows an opponent's range on a raise with
    P(raise | hand at percentile u) = noise * f + (1 - noise) * [u in the top f]
where f is how often HE takes that action (learned every hand). E17 measured with the real
cards that frequent bettors (V2, the challenger, rangeev, random bots) bet with nearly random
hands, while rare bettors (nit, v1) bet with strong ones. So noise is a function of f:
    noise = clip(a + b * f, 0.02, 0.95)      separately preflop and postflop
CMA-ES tunes (a, b) for both streets, the noise of calls, the risk floor once only one opponent
is left (mu_floor_hu) and our own bet/bluff handicap (raise_margin: lower = Apex bets and
bluffs more). Lineups: six-seat mixed tables from the TRAIN types + the challenger, the live
class table (challenger, V2, v1, nit, maniac) and heads-up matches against single types.
The TEST families (gen_lag, gen_passive, gen_eq1, gen_tilt) are never used here.

    python -m train.tune_noise --generations 10 --popsize 8 --matches 480 --out results/e17/tune
"""

import argparse
import json
import multiprocessing as mp
import os
import random
import time
from pathlib import Path

import numpy as np

from arena.match import MatchConfig
from arena.tournament import _job

TRAIN = ("v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,"
         "stab_bot,gen_eq,gen_chart,gen_shove,gavin")
LIVE = ("gavin", "v2", "v1", "nit", "maniac")
# name: (low, high, start)
SPACE = {
    "post_a": (-0.6, 0.6, -0.1),
    "post_b": (0.0, 6.0, 3.3),
    "pf_a": (-0.6, 0.6, 0.0),
    "pf_b": (0.0, 4.0, 1.6),
    "call": (0.02, 0.6, 0.15),
    "mu_floor_hu": (0.0, 26.53, 15.0),
    "raise_margin": (0.0, 0.15, 0.0489),
}
NAMES = list(SPACE)


def to_values(x):
    return {k: SPACE[k][0] + float(np.clip(u, 0, 1)) * (SPACE[k][1] - SPACE[k][0]) for k, u in zip(NAMES, x)}


def to_unit(values):
    return [(values.get(k, SPACE[k][2]) - SPACE[k][0]) / (SPACE[k][1] - SPACE[k][0]) for k in NAMES]


def overrides(v):
    r = lambda z: round(z, 4)
    return {"noise_map": {"post_raise": [r(v["post_a"]), r(v["post_b"])], "pf_raise": [r(v["pf_a"]), r(v["pf_b"])],
                          "call": r(v["call"])},
            "mu_floor_hu": r(v["mu_floor_hu"]), "params": {"raise_margin": r(v["raise_margin"])}}


def bot(v):
    return "apex_final:" + json.dumps(overrides(v), separators=(",", ":"))


def lineups(types, n, seed):
    """(opponents, hero seat, seed): 1/2 mixed six-seat, 1/4 live class table, 1/4 heads-up."""
    rng = random.Random(seed)
    out = []
    for i in range(n):
        kind = i % 4
        if kind in (0, 2):
            opps = [rng.choice(types) for _ in range(5)]
        elif kind == 1:
            opps = list(LIVE)
            rng.shuffle(opps)
        else:
            opps = [rng.choice(types)]
        out.append((opps, rng.randrange(len(opps) + 1), seed * 1_000_003 + i))
    return out


def evaluate(pool_exec, names, games):
    cfg = vars(MatchConfig())
    jobs, owner, kinds = [], [], []
    for c, name in enumerate(names):
        for opps, seat, seed in games:
            jobs.append((opps[:seat] + [name] + opps[seat:], seed, cfg, 1, seat))
            owner.append(c)
            kinds.append(len(opps))
    wins = np.zeros(len(names))
    counts = np.zeros(len(names))
    for k, out in enumerate(pool_exec.imap(_job, jobs, chunksize=2)):
        m = out[0]
        wins[owner[k]] += m["seats"][m["hero_seat"]]["win_share"]
        counts[owner[k]] += 1
    return wins / counts


def main(argv=None):
    import cma
    ap = argparse.ArgumentParser()
    ap.add_argument("--generations", type=int, default=10)
    ap.add_argument("--popsize", type=int, default=8)
    ap.add_argument("--matches", type=int, default=480)
    ap.add_argument("--types", default=TRAIN)
    ap.add_argument("--sigma0", type=float, default=0.2)
    ap.add_argument("--seed", type=int, default=1700)
    ap.add_argument("--out", default="results/e17/tune")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    types = a.types.split(",")
    start = {k: v[2] for k, v in SPACE.items()}
    es = cma.CMAEvolutionStrategy(to_unit(start), a.sigma0,
                                  {"popsize": a.popsize, "bounds": [0, 1], "seed": a.seed, "verbose": -9})
    history = []
    with mp.get_context("fork").Pool(a.workers) as pool_exec:
        for g in range(a.generations):
            t = time.time()
            xs = es.ask()
            vals = [to_values(x) for x in xs] + [to_values(es.mean)]
            names = [bot(v) for v in vals] + ["apex_final"]           # + the current live bot
            scores = evaluate(pool_exec, names, lineups(types, a.matches, a.seed + g))
            es.tell(xs, [-s for s in scores[:len(xs)]])
            i = int(np.argmax(scores[:len(xs)]))
            rec = {"generation": g, "best": scores[i], "mean": float(scores[:len(xs)].mean()),
                   "incumbent": scores[len(xs)], "live_bot": scores[-1], "best_values": vals[i],
                   "incumbent_values": vals[len(xs)], "secs": time.time() - t}
            history.append(rec)
            print(f"gen {g}: best {scores[i]:.3f} mean {rec['mean']:.3f} incumbent {rec['incumbent']:.3f} "
                  f"live-bot {rec['live_bot']:.3f} ({rec['secs']:.0f}s) "
                  f"{json.dumps({k: round(v, 3) for k, v in vals[len(xs)].items()})}", flush=True)
            (out / "history.json").write_text(json.dumps(history, indent=1))
    final = to_values(es.mean)
    (out / "final.json").write_text(json.dumps({"values": final, "overrides": overrides(final), "types": types},
                                               indent=1))
    print("final:", json.dumps(overrides(final)))


if __name__ == "__main__":
    main()
