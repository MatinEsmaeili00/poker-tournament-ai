"""
Learn the table-adaptive risk attitude (E15) from matches against many opponent types.

The tournament utility needs mu = our expected chips/hand at this table. E14 showed the best
mu differs hugely by table (calling stations ~100, maniacs ~30) and tracks the chips/hand the
bot actually wins there. So we learn, from recorded matches of the reference bot, how its
realized chips/hand depends on the table read (the opponent-model style numbers at the end of
each match, apex/adaptive.py):

    profit / hands  ~  b0 + sum_k b_k * feature_k        (least squares weighted by hands, ridge)

and the bot uses mu = scale * prediction (clipped), with `scale` chosen on separate seeds.

    python -m train.fit_mu results/e15/features/*.matches.json --exclude gen_lag,gen_passive,gen_eq1,gen_tilt \
        --out models/mu_model.json
"""

import argparse
import json
from pathlib import Path

import numpy as np

from apex.adaptive import FEATURES


def load(paths, exclude=()):
    X, y, w, tags = [], [], [], []
    for path in paths:
        for m in json.load(open(path)):
            seat = m.get("hero_seat")
            if seat is None:
                continue
            hero = m["seats"][seat]
            extra = hero.get("extra") or {}
            feats = extra.get("features_all")
            hands = extra.get("hands") or 0
            if not feats or hands <= 0:
                continue
            opps = [s["strategy"] for i, s in enumerate(m["seats"]) if i != seat]
            if any(o in exclude for o in opps):
                continue
            X.append([feats[k] for k in FEATURES])
            y.append(extra["profit"] / hands)
            w.append(hands)
            tags.append(Path(path).stem)
    return np.array(X), np.array(y), np.array(w, dtype=float), tags


def fit(X, y, w, ridge=1.0):
    A = np.hstack([np.ones((len(X), 1)), X])
    W = w / w.mean()
    reg = ridge * np.eye(A.shape[1])
    reg[0, 0] = 0.0
    beta = np.linalg.solve(A.T @ (A * W[:, None]) + reg, A.T @ (W * y))
    pred = A @ beta
    resid = y - pred
    r2 = 1 - np.sum(W * resid ** 2) / np.sum(W * (y - np.average(y, weights=W)) ** 2)
    return beta, r2


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--exclude", default="", help="opponent types to leave out (held-out families)")
    ap.add_argument("--ridge", type=float, default=1.0)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    exclude = set(filter(None, a.exclude.split(",")))
    X, y, w, tags = load(a.paths, exclude)
    beta, r2 = fit(X, y, w, a.ridge)
    print(f"{len(y)} matches, weighted R^2 = {r2:.3f}")
    print("  intercept", round(beta[0], 2))
    for k, b in zip(FEATURES, beta[1:]):
        print(f"  {k:<7} {b:+8.2f}")
    per = {}
    A = np.hstack([np.ones((len(X), 1)), X])
    for tag, row, yi, wi in zip(tags, A, y, w):
        p = per.setdefault(tag, [0.0, 0.0, 0.0])
        p[0] += wi * yi
        p[1] += wi * float(row @ beta)
        p[2] += wi
    print(f"\n{'source':<40} {'realized':>9} {'predicted':>9}  chips/hand")
    for tag, (sy, sp, sw) in sorted(per.items()):
        print(f"{tag[:40]:<40} {sy / sw:>9.1f} {sp / sw:>9.1f}")
    if a.out:
        model = {"intercept": round(float(beta[0]) * a.scale, 3),
                 "coef": {k: round(float(b) * a.scale, 3) for k, b in zip(FEATURES, beta[1:])},
                 "scale": a.scale, "r2": round(float(r2), 4), "matches": int(len(y)),
                 "excluded": sorted(exclude), "sources": sorted(set(tags))}
        Path(a.out).write_text(json.dumps(model, indent=1))
        print("wrote", a.out)


if __name__ == "__main__":
    main()
