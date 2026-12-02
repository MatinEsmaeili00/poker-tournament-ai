"""
Fit population priors for the opponent model from recorded matches (empirical Bayes).

    python -m train.fit_priors results/raw/rec/*.jsonl.gz --out models/priors.json

For each situation:
  aggression  pooled mean m; prior strength from the spread between opponents
              (Beta-binomial method of moments: k = m(1-m)/var_between - 1, clipped to [2, 40]);
              a diverse population -> weak prior -> each opponent's own data dominates sooner.
  continue    pooled logistic fit of P(continue | price) (same slope as the model),
              stored as (reference price 0.33, P(continue) there).
  eta         average of per-opponent showdown-noise posteriors (prior for new opponents).
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np

from apex.opponents import AGGRESSION_PRIORS, CONTINUE_PRIORS, ETA_GRID, PRICE_CENTER, SLOPE

from .replay import replay_per_file


def fit_logistic_alpha(obs):
    if not obs:
        return None
    offsets = np.array([SLOPE * (p - PRICE_CENTER) for p, _ in obs])
    ys = np.array([y for _, y in obs])
    alpha = 0.0
    for _ in range(50):
        p = 1 / (1 + np.exp(-(alpha - offsets)))
        g = float(np.sum(ys - p)) - alpha * 1e-3
        h = -float(np.sum(p * (1 - p))) - 1e-3
        step = g / h
        alpha -= max(-2, min(2, step))
        if abs(step) < 1e-7:
            break
    return alpha


def fit(models, min_trials=5):
    priors = {"aggression": {}, "continue": {}, "n_opponents": len(models)}
    for sit in AGGRESSION_PRIORS:
        hits = np.array([m.aggression[sit].hits for m in models], float)
        trials = np.array([m.aggression[sit].trials for m in models], float)
        if trials.sum() < 20:
            priors["aggression"][sit] = list(AGGRESSION_PRIORS[sit])
            continue
        mean = hits.sum() / trials.sum()
        keep = trials >= min_trials
        if keep.sum() >= 5:
            rates = hits[keep] / trials[keep]
            noise = np.mean(mean * (1 - mean) / trials[keep])
            var_between = max(rates.var() - noise, 1e-4)
            strength = float(np.clip(mean * (1 - mean) / var_between - 1, 2, 40))
        else:
            strength = AGGRESSION_PRIORS[sit][1]
        priors["aggression"][sit] = [round(float(mean), 4), round(strength, 2)]
    for sit in CONTINUE_PRIORS:
        obs = [o for m in models for o in m.continuing[sit].observations]
        alpha = fit_logistic_alpha(obs)
        if alpha is None or len(obs) < 20:
            priors["continue"][sit] = list(CONTINUE_PRIORS[sit])
        else:
            priors["continue"][sit] = [PRICE_CENTER, round(1 / (1 + math.exp(-alpha)), 4)]
        priors["continue"][sit].append(len(obs))
    posts = [np.exp(m.eta_log_post) / np.exp(m.eta_log_post).sum() for m in models if m.showdowns >= 3]
    if posts:
        priors["eta_prior"] = [round(float(x), 4) for x in np.mean(posts, axis=0)]
    return priors


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--me")
    ap.add_argument("--out", default="models/priors.json")
    a = ap.parse_args(argv)
    models = replay_per_file(a.paths, me=a.me)
    priors = fit(models)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(priors, indent=1))
    print(json.dumps(priors, indent=1))
    print(f"eta grid: {ETA_GRID.tolist()}")


if __name__ == "__main__":
    main()
