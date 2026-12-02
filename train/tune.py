"""
Parallel tournament training: CMA-ES over Apex's parameters, maximizing tournament win rate.

Each generation: CMA-ES proposes `popsize` parameter vectors; every candidate plays the SAME
`matches` (same seeds, lineups and hero seats = common random numbers) against the training
population (which can include copies of Apex itself = self-play); the score is the mean win
share. All matches of a generation run in parallel on every core.

    python -m train.tune --generations 10 --popsize 12 --matches 300 --out results/tune/run1

The held-out validation (TEST families, legacy pool, new seeds) is a separate step
(arena.tournament with the best parameters), never part of this loop.
"""

import argparse
import json
import multiprocessing as mp
import os
import random
import time
from pathlib import Path

import numpy as np

from apex.tunable import SPACE, bot_name, defaults
from arena.match import MatchConfig
from arena.tournament import _job

TRAIN_POOL = ("v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,"
              "stab_bot,gen_eq,gen_chart,gen_shove,gen_eq,gen_chart,gen_shove")
NAMES = list(SPACE)


def to_params(x):
    return {k: SPACE[k][0] + float(np.clip(v, 0, 1)) * (SPACE[k][1] - SPACE[k][0]) for k, v in zip(NAMES, x)}


def to_unit(params):
    return [(params[k] - SPACE[k][0]) / (SPACE[k][1] - SPACE[k][0]) for k in NAMES]


def lineups(pool, n_matches, seed, self_play=None):
    rng = random.Random(seed)
    out = []
    for i in range(n_matches):
        opps = [rng.choice(pool) for _ in range(5)]
        if self_play and rng.random() < 0.3:
            opps[rng.randrange(5)] = self_play
        out.append((opps, i % 6, seed * 1_000_003 + i))
    return out


def evaluate(pool_exec, candidates, games, flags):
    cfg = vars(MatchConfig())
    jobs, owner = [], []
    for c, params in enumerate(candidates):
        name = bot_name(params, **flags)
        for opps, seat, seed in games:
            jobs.append((opps[:seat] + [name] + opps[seat:], seed, cfg, 1, seat))
            owner.append(c)
    scores = np.zeros(len(candidates))
    counts = np.zeros(len(candidates))
    busts = np.zeros(len(candidates))
    for k, out in enumerate(pool_exec.imap(_job, jobs, chunksize=2)):
        m = out[0]
        hero = m["seats"][m["hero_seat"]]
        scores[owner[k]] += hero["win_share"]
        busts[owner[k]] += hero["busted"]
        counts[owner[k]] += 1
    return scores / counts, busts / counts


def main(argv=None):
    import cma
    ap = argparse.ArgumentParser()
    ap.add_argument("--generations", type=int, default=10)
    ap.add_argument("--popsize", type=int, default=12)
    ap.add_argument("--matches", type=int, default=300)
    ap.add_argument("--pool", default=TRAIN_POOL)
    ap.add_argument("--self-play", default="apex_sized", help="bot copied into ~30%% of lineups ('' = none)")
    ap.add_argument("--tournament", action="store_true", help="tune with the tournament utility on")
    ap.add_argument("--priors", action="store_true", help="use models/priors.json")
    ap.add_argument("--seed", type=int, default=1000)
    ap.add_argument("--sigma0", type=float, default=0.2)
    ap.add_argument("--start", help="JSON params to start from (default: hand-set defaults)")
    ap.add_argument("--out", default="results/tune/run")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    flags = {"tournament": a.tournament}
    if a.priors:
        flags["priors"] = True
    start = defaults() if not a.start else {**defaults(), **json.loads(a.start)}
    es = cma.CMAEvolutionStrategy(to_unit(start), a.sigma0,
                                  {"popsize": a.popsize, "bounds": [0, 1], "seed": a.seed, "verbose": -9})
    pool = a.pool.split(",")
    history = []
    best = (None, -1.0)
    with mp.get_context("fork").Pool(a.workers) as pool_exec:
        for g in range(a.generations):
            t = time.time()
            xs = es.ask()
            cands = [to_params(x) for x in xs]
            # the incumbent (CMA mean) is evaluated too, as a reference on the same games
            cands.append(to_params(es.mean))
            games = lineups(pool, a.matches, a.seed + g, a.self_play or None)
            scores, busts = evaluate(pool_exec, cands, games, flags)
            es.tell(xs, [-s for s in scores[:-1]])
            i = int(np.argmax(scores[:-1]))
            rec = {"generation": g, "best": scores[i], "mean": float(scores[:-1].mean()), "incumbent": scores[-1],
                   "best_bust": busts[i], "best_params": cands[i], "mean_params": cands[-1], "secs": time.time() - t}
            history.append(rec)
            if scores[-1] > best[1]:
                best = (cands[-1], scores[-1])
            print(f"gen {g}: best {scores[i]:.3f} mean {scores[:-1].mean():.3f} incumbent {scores[-1]:.3f} "
                  f"({time.time() - t:.0f}s) mean params {json.dumps({k: round(v, 3) for k, v in cands[-1].items()})}",
                  flush=True)
            (out / "history.json").write_text(json.dumps(history, indent=1))
    final = to_params(es.mean)
    (out / "final_params.json").write_text(json.dumps({"final_mean": final, "best_incumbent": best[0],
                                                       "flags": flags}, indent=1))
    print("final mean params:", json.dumps(final))


if __name__ == "__main__":
    main()
