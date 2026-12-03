"""
E17d: fit the bluff read by maximum likelihood on where opponents' REAL hands sat in our ranges.

Input: rows written by `bench.bet_honesty --dump` (arena only: the real cards are a measurement, the
bot never sees them). For an action the tracker reads as "the top f of his range, plus noise", the
real hand falls below the cut with probability  noise * (1 - f)  (if the range was right). So each row
is a Bernoulli observation  y = [real percentile < 1 - f],  p = noise(x) * (1 - f),  with

    noise(x) = sigmoid(w . x),   x from: 1, f, vpip (his VPIP estimate at that moment), f * vpip

Model choice by leave-one-bot-type-out cross-validation on the training types (log-likelihood per
row on the type left out), so a model must predict bot types it has not seen. The held-out families
(gen_lag, gen_passive, gen_eq1, gen_tilt) are only reported, never used for choosing.

    python -m train.fit_bluff_read --train results/e17/honesty/train_*.jsonl results/e17/honesty/live_six.jsonl \
        results/e17/honesty/hu_*.jsonl --heldout results/e17/honesty/heldout_six.jsonl \
        results/e17/honesty/hu_heldout_*.jsonl --out models/bluff_read_e17d.json
"""

import argparse
import glob
import json
from collections import defaultdict

import numpy as np

MODELS = {                      # name -> features of the linear score
    "const": (),
    "f": ("f",),
    "f+vpip": ("f", "vpip"),
    "f*vpip": ("f", "vpip", "f_vpip"),
}
TUNED_E17 = {"post_raise": [-0.2928, 4.2784], "pf_raise": [0.1016, 0.0], "call": 0.1282}


def load(paths):
    rows = []
    for pattern in paths:
        for path in sorted(glob.glob(pattern)):
            with open(path) as fh:
                rows += [json.loads(line) for line in fh]
    return rows


def cls(r):
    if r["action"] == "raise":
        return ("pf" if r["street"] == "PREFLOP" else "post") + "_raise"
    if r["action"] == "call":
        return "call"
    return None


def arrays(rows, feats):
    f = np.array([r["f"] for r in rows])
    v = np.array([r["vpip"] for r in rows])
    cols = {"f": f, "vpip": v, "f_vpip": f * v}
    X = np.column_stack([np.ones(len(rows))] + [cols[k] for k in feats])
    y = np.array([1.0 if r["real"] < 1 - r["f"] else 0.0 for r in rows])
    return X, y, 1 - f


def loglik(w, X, y, q):
    n = 1 / (1 + np.exp(-(X @ w)))
    p = np.clip(n * q, 1e-6, 1 - 1e-6)
    return y * np.log(p) + (1 - y) * np.log(1 - p)


def fit(X, y, q, ridge=1e-3, iters=100):
    """Fisher scoring for p = sigmoid(Xw) * q."""
    w = np.zeros(X.shape[1])
    w[0] = -1.0
    for _ in range(iters):
        n = 1 / (1 + np.exp(-(X @ w)))
        p = np.clip(n * q, 1e-6, 1 - 1e-6)
        dp = q * n * (1 - n)
        g = X.T @ ((y / p - (1 - y) / (1 - p)) * dp) - ridge * w
        info = (X * (dp ** 2 / (p * (1 - p)))[:, None]).T @ X + ridge * np.eye(len(w))
        step = np.linalg.solve(info, g)
        w += np.clip(step, -2, 2)
        if np.abs(step).max() < 1e-7:
            break
    return w


def lin_noise(spec, rows):
    if isinstance(spec, (int, float)):
        return np.full(len(rows), float(spec))
    a, b = spec
    return np.clip(a + b * np.array([r["f"] for r in rows]), 0.02, 0.95)


def fixed_ll(noise, rows):
    y = np.array([1.0 if r["real"] < 1 - r["f"] else 0.0 for r in rows])
    p = np.clip(noise * (1 - np.array([r["f"] for r in rows])), 1e-6, 1 - 1e-6)
    return y * np.log(p) + (1 - y) * np.log(1 - p)


def to_spec(w, feats):
    spec = {"intercept": round(float(w[0]), 4)}
    for k, v in zip(feats, w[1:]):
        spec[k] = round(float(v), 4)
    return spec


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", nargs="+", required=True)
    ap.add_argument("--heldout", nargs="+", default=[])
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    train = [r for r in load(a.train) if cls(r) and r["f"] < 0.98 and "apex" not in r["who"]]
    held = [r for r in load(a.heldout) if cls(r) and r["f"] < 0.98 and "apex" not in r["who"]]
    print(f"{len(train)} training rows ({len(set(r['who'] for r in train))} bot types), {len(held)} held-out rows\n")
    chosen = {}
    report = {}
    for c in ("post_raise", "pf_raise", "call"):
        tr = [r for r in train if cls(r) == c]
        he = [r for r in held if cls(r) == c]
        types = sorted(set(r["who"] for r in tr))
        print(f"## {c}: {len(tr)} rows, {len(types)} types")
        print("| model | CV log-lik/row (leave one type out) | held-out log-lik/row |")
        print("|---|---:|---:|")
        base = TUNED_E17[c]
        cv_tuned = np.mean(fixed_ll(lin_noise(base, tr), tr))
        print(f"| fixed 0.10 (live bot) | {np.mean(fixed_ll(lin_noise(0.10 if c != 'call' else 0.15, tr), tr)):.4f} | "
              f"{np.mean(fixed_ll(lin_noise(0.10 if c != 'call' else 0.15, he), he)) if he else float('nan'):.4f} |")
        print(f"| tuned E17 map (CMA-ES) | {cv_tuned:.4f} | "
              f"{np.mean(fixed_ll(lin_noise(base, he), he)) if he else float('nan'):.4f} |")
        best = None
        for name, feats in MODELS.items():
            lls = []
            for t in types:                              # leave one bot type out
                fit_rows = [r for r in tr if r["who"] != t]
                test_rows = [r for r in tr if r["who"] == t]
                w = fit(*arrays(fit_rows, feats))
                lls.append(loglik(w, *arrays(test_rows, feats)))
            cv = float(np.mean(np.concatenate(lls)))
            w = fit(*arrays(tr, feats))
            ho = float(np.mean(loglik(w, *arrays(he, feats)))) if he else float("nan")
            print(f"| {name} | {cv:.4f} | {ho:.4f} |")
            if best is None or cv > best[0]:
                best = (cv, name, feats, w)
        cv, name, feats, w = best
        chosen[c] = (name, feats, w)
        print(f"\nchosen: {name} {to_spec(w, feats)}\n")
        # calibration per bot type: observed implied noise vs the chosen model's mean prediction
        print("| type | rows | mean f | his VPIP | observed noise | chosen model | tuned E17 map |")
        print("|---|---:|---:|---:|---:|---:|---:|")
        by = defaultdict(list)
        held_types = {r["who"] for r in he}
        for r in tr + he:
            by[r["who"]].append(r)
        for t, rs in sorted(by.items(), key=lambda kv: np.mean([r["f"] for r in kv[1]])):
            X, y, q = arrays(rs, feats)
            pred = 1 / (1 + np.exp(-(X @ w)))
            obs = y.mean() / max(q.mean(), 1e-6)
            mark = " (held out)" if t in held_types else ""
            print(f"| {t}{mark} | {len(rs)} | {np.mean([r['f'] for r in rs]):.2f} | {np.mean([r['vpip'] for r in rs]):.2f} | "
                  f"{obs:.2f} | {pred.mean():.2f} | {lin_noise(base, rs).mean():.2f} |")
        print()
        report[c] = {"model": name, "spec": to_spec(w, feats), "cv_loglik": cv}
    if a.out:
        noise_map = {}
        for c in ("post_raise", "pf_raise"):
            noise_map[c] = report[c]["spec"]
        # the tracker takes one constant for calls: the chosen model's mean prediction on the training rows
        name, feats, w = chosen["call"]
        calls = [r for r in train if cls(r) == "call"]
        X, _, _ = arrays(calls, feats)
        noise_map["call"] = round(float(np.mean(1 / (1 + np.exp(-(X @ w))))), 4)
        json.dump({"noise_map": noise_map, "fit": report}, open(a.out, "w"), indent=1)
        print(f"wrote {a.out}: {json.dumps(noise_map)}")


if __name__ == "__main__":
    main()
