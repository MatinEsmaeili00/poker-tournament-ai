"""
Fit the tournament-utility model (apex/tournament.py) to simulated match trajectories.

Data: arena runs with --record-stacks (results/*.matches.json). Every (match, hand, seat)
with chips gives one example: features = all stacks at the start of that hand + hands left,
label = that seat's final win share (1, 1/k for a k-way tie, or 0).

We pick sigma (chip volatility per sqrt(hand)) and the hero's drift by minimizing log loss,
then print a calibration table (predicted vs observed win rate per probability bucket).

    python -m train.fit_utility results/util/*.matches.json [--hero apex]
"""

import argparse
import json
import math

import numpy as np

from apex.tournament import win_probability


def load(paths, max_hands=100, hero=None, stride=1):
    rows, labels, hands_left, is_hero = [], [], [], []
    for path in paths:
        for match in json.loads(open(path).read()):
            if not match.get("stacks"):
                continue
            shares = [s["win_share"] for s in match["seats"]]
            names = [s["strategy"] for s in match["seats"]]
            for hand_number, stacks in match["stacks"][::stride]:
                h = max_hands - hand_number + 1
                for i, s in enumerate(stacks):
                    if s <= 0:
                        continue
                    rows.append([s] + stacks[:i] + stacks[i + 1:])
                    labels.append(shares[i])
                    hands_left.append(h)
                    is_hero.append(hero is not None and names[i] == hero)
    return np.array(rows, float), np.array(labels), np.array(hands_left), np.array(is_hero)


def predict(x, h, sigma, mu_me=0.0, hero_mask=None):
    out = np.empty(len(x))
    for hv in np.unique(h):
        m = h == hv
        if hero_mask is None:
            out[m] = win_probability(x[m], hv, sigma)
        else:
            mh = m & hero_mask
            mo = m & ~hero_mask
            if mh.any():
                out[mh] = win_probability(x[mh], hv, sigma, mu_me=mu_me)
            if mo.any():
                out[mo] = win_probability(x[mo], hv, sigma)
    return out


def log_loss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--hero")
    ap.add_argument("--stride", type=int, default=3, help="use every k-th hand (speed)")
    args = ap.parse_args(argv)
    x, y, h, hero = load(args.paths, hero=args.hero, stride=args.stride)
    print(f"{len(y)} examples from {len(args.paths)} files; base rate {y.mean():.3f}")

    best = None
    for sigma in (40, 60, 80, 100, 125, 150, 175, 200, 250, 300, 400):
        loss = log_loss(predict(x, h, sigma), y)
        print(f"  sigma={sigma:>4}: log loss {loss:.4f}")
        if best is None or loss < best[1]:
            best = (sigma, loss)
    sigma = best[0]
    print(f"best sigma = {sigma} (log loss {best[1]:.4f}; constant baseline {log_loss(np.full(len(y), y.mean()), y):.4f})")

    mu = 0.0
    if args.hero and hero.any():
        results = []
        for mu_me in (-10, -5, 0, 5, 10, 15, 20, 30):
            results.append((log_loss(predict(x, h, sigma, mu_me, hero), y), mu_me))
        print("hero drift (chips/hand):", ", ".join(f"{m:+d}: {l:.4f}" for l, m in results))
        mu = min(results)[1]

    p = predict(x, h, sigma, mu, hero if args.hero else None)
    print("\ncalibration (predicted bucket -> observed win share, n)")
    edges = [0, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9, 1.0001]
    for lo, hi in zip(edges, edges[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum():
            print(f"  [{lo:.2f}, {hi:.2f}): predicted {p[m].mean():.3f}  observed {y[m].mean():.3f}  n={m.sum()}")
    for lo, hi in ((1, 25), (26, 50), (51, 75), (76, 100)):
        m = (h >= lo) & (h <= hi)
        if m.sum():
            print(f"  hands left {lo:>3}-{hi:<3}: log loss {log_loss(p[m], y[m]):.4f}  n={m.sum()}")
    print(json.dumps({"sigma": sigma, "mu_me": mu}))


if __name__ == "__main__":
    main()
