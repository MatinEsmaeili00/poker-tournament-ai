"""
Train the table-adaptive risk attitude (E15) by playing: CMA-ES over the coefficients of

    mu = intercept + sum_k coef_k * table_feature_k          (clipped to mu_bounds)

where the table features are the opponent-model style numbers (apex/adaptive.py). Everything
else is the final bot (models/final_config.json). The training population is deliberately
varied — half of the lineups are 5 copies of one opponent type, half are random mixes — so the
coefficients must work at every kind of table. Only TRAIN opponent types are used; the TEST
families stay held out for validation.

    python -m train.tune_mu --generations 8 --popsize 8 --matches 400 --out results/e15/tune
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

TYPES = ("v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,"
         "stab_bot,gen_eq,gen_chart,gen_shove")
# name: (low, high, start)
# The features with weight in the chips/hand regression (train/fit_mu.py, E15).
SPACE = {
    "intercept": (-100.0, 200.0, 26.5),
    "vpip": (-200.0, 400.0, 0.0),
    "pfr": (-400.0, 200.0, 0.0),
    "a_post": (-200.0, 300.0, 0.0),
    "a_pf": (-400.0, 200.0, 0.0),
}
NAMES = list(SPACE)


def to_model(x):
    v = {k: SPACE[k][0] + float(np.clip(u, 0, 1)) * (SPACE[k][1] - SPACE[k][0]) for k, u in zip(NAMES, x)}
    return {"intercept": round(v.pop("intercept"), 3), "coef": {k: round(c, 3) for k, c in v.items()}}


def to_unit(model):
    flat = {"intercept": model["intercept"], **model["coef"]}
    return [(flat.get(k, SPACE[k][2]) - SPACE[k][0]) / (SPACE[k][1] - SPACE[k][0]) for k in NAMES]


def bot(model, bounds):
    return "apex_final:" + json.dumps({"adaptive_mu": True, "mu_model": model, "mu_bounds": bounds},
                                      separators=(",", ":"))


def lineups(types, n, seed):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        if i % 2 == 0:
            opps = [rng.choice(types)] * 5               # a homogeneous table
        else:
            opps = [rng.choice(types) for _ in range(5)]  # a mixed table
        out.append((opps, i % 6, seed * 1_000_003 + i))
    return out


def evaluate(pool_exec, names, games):
    cfg = vars(MatchConfig())
    jobs, owner = [], []
    for c, name in enumerate(names):
        for opps, seat, seed in games:
            jobs.append((opps[:seat] + [name] + opps[seat:], seed, cfg, 1, seat))
            owner.append(c)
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
    ap.add_argument("--generations", type=int, default=8)
    ap.add_argument("--popsize", type=int, default=8)
    ap.add_argument("--matches", type=int, default=400)
    ap.add_argument("--types", default=TYPES)
    ap.add_argument("--start", help="JSON mu_model to start from")
    ap.add_argument("--bounds", default="10,150")
    ap.add_argument("--sigma0", type=float, default=0.15)
    ap.add_argument("--seed", type=int, default=1600)
    ap.add_argument("--out", default="results/e15/tune")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    bounds = [float(x) for x in a.bounds.split(",")]
    start = json.loads(a.start) if a.start else {"intercept": SPACE["intercept"][2], "coef": {}}
    types = a.types.split(",")
    es = cma.CMAEvolutionStrategy(to_unit(start), a.sigma0,
                                  {"popsize": a.popsize, "bounds": [0, 1], "seed": a.seed, "verbose": -9})
    history = []
    with mp.get_context("fork").Pool(a.workers) as pool_exec:
        for g in range(a.generations):
            t = time.time()
            xs = es.ask()
            models = [to_model(x) for x in xs] + [to_model(es.mean)]
            names = [bot(m, bounds) for m in models] + ["apex_final"]      # + the fixed-mu reference
            scores = evaluate(pool_exec, names, lineups(types, a.matches, a.seed + g))
            es.tell(xs, [-s for s in scores[:len(xs)]])
            i = int(np.argmax(scores[:len(xs)]))
            rec = {"generation": g, "best": scores[i], "mean": float(scores[:len(xs)].mean()),
                   "incumbent": scores[len(xs)], "fixed_mu": scores[-1], "best_model": models[i],
                   "incumbent_model": models[len(xs)], "secs": time.time() - t}
            history.append(rec)
            print(f"gen {g}: best {scores[i]:.3f} mean {rec['mean']:.3f} incumbent {rec['incumbent']:.3f} "
                  f"fixed-mu {rec['fixed_mu']:.3f} ({rec['secs']:.0f}s) incumbent {json.dumps(models[len(xs)])}",
                  flush=True)
            (out / "history.json").write_text(json.dumps(history, indent=1))
    final = to_model(es.mean)
    (out / "final_model.json").write_text(json.dumps({**final, "bounds": bounds, "types": types}, indent=1))
    print("final:", json.dumps(final))


if __name__ == "__main__":
    main()
