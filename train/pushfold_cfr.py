"""
Heads-up push/fold equilibrium by CFR+ (Tammelin 2014) on the GPU-computed equity matrix.

Game (the official engine's heads-up rules: the dealer posts the small blind and acts first
preflop): effective stack S. The small blind either shoves S or folds; the big blind then
calls or folds. Payoffs to the small blind (chips):
    fold                         -sb
    shove, big blind folds       +bb
    shove, big blind calls       2*S*equity(i, j) - S
Information sets are the 1326 concrete hands (card removal is exact: conflicting hand
pairs have weight 0). CFR+ with alternating updates and linear averaging; convergence is
shown by the exploitability of the average strategies (chips per hand, -> 0).

    native/hu_equity models/hu_equity.f32 20000     # GPU equity matrix (2.7 s)
    python -m train.pushfold_cfr --out models/pushfold.json
"""

import argparse
import json
from pathlib import Path

import numpy as np

from apex.cards import COMBOS, combo_class


def solve(E, valid, S, sb=10, bb=20, iters=1500):
    n = E.shape[0]
    W = valid.astype(np.float64)
    M = np.where(valid, 2.0 * S * E - S, 0.0)           # SB payoff when called
    reg_sb = np.zeros((n, 2))                           # actions: fold, shove
    reg_bb = np.zeros((n, 2))                           # actions: fold, call
    avg_p = np.zeros(n)
    avg_q = np.zeros(n)
    wsum = 0.0

    def strat(reg):
        pos = np.maximum(reg, 0)
        tot = pos.sum(axis=1)
        return np.where(tot > 0, pos[:, 1] / np.where(tot > 0, tot, 1), 0.5)

    for t in range(1, iters + 1):
        p = strat(reg_sb)
        q = strat(reg_bb)
        # small blind update vs current big blind strategy
        v_fold = -sb * W.sum(axis=1)
        v_shove = bb * (W @ (1 - q)) + M @ q
        v = (1 - p) * v_fold + p * v_shove
        reg_sb[:, 0] = np.maximum(reg_sb[:, 0] + v_fold - v, 0)
        reg_sb[:, 1] = np.maximum(reg_sb[:, 1] + v_shove - v, 0)
        p = strat(reg_sb)
        # big blind update vs the new small blind strategy (alternating)
        b_fold = -bb * (W.T @ p)
        b_call = -(M.T @ p)
        b = (1 - q) * b_fold + q * b_call
        reg_bb[:, 0] = np.maximum(reg_bb[:, 0] + b_fold - b, 0)
        reg_bb[:, 1] = np.maximum(reg_bb[:, 1] + b_call - b, 0)
        q = strat(reg_bb)
        avg_p += t * p
        avg_q += t * q
        wsum += t
    p, q = avg_p / wsum, avg_q / wsum
    return p, q, exploitability(W, M, p, q, sb, bb)


def exploitability(W, M, p, q, sb, bb):
    """Average gain (chips/hand) of best responses against the strategies; 0 at equilibrium."""
    total = W.sum()
    v_fold = -sb * W.sum(axis=1)
    v_shove = bb * (W @ (1 - q)) + M @ q
    br_sb = np.maximum(v_fold, v_shove).sum() / total
    cur_sb = ((1 - p) * v_fold + p * v_shove).sum() / total
    b_fold = -bb * (W.T @ p)
    b_call = -(M.T @ p)
    sb_folds = sb * (W.T @ (1 - p))          # big blind wins the small blind when it folds
    br_bb = (np.maximum(b_fold, b_call) + sb_folds).sum() / total
    cur_bb = -cur_sb                         # zero-sum
    return 0.5 * ((br_sb - cur_sb) + (br_bb - cur_bb))


def from_classes(table):
    return np.array([table[combo_class(int(a), int(b))] for a, b in COMBOS])


def class_table(x):
    """Average over the combos of each of the 169 classes."""
    out = {}
    for i, (a, b) in enumerate(COMBOS):
        out.setdefault(combo_class(int(a), int(b)), []).append(float(x[i]))
    return {k: round(sum(v) / len(v), 4) for k, v in out.items()}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--equity", default="models/hu_equity.f32")
    ap.add_argument("--out", default="models/pushfold.json")
    ap.add_argument("--iters", type=int, default=1500)
    ap.add_argument("--depths", default="2-25", help="stack depths in big blinds")
    a = ap.parse_args(argv)
    E = np.fromfile(a.equity, dtype=np.float32).reshape(1326, 1326).astype(np.float64)
    valid = E >= 0
    lo, hi = (int(x) for x in a.depths.split("-"))
    result = {"sb": 10, "bb": 20, "depths": {}}
    print(" bb | SB shove % | BB call % | exploitability (chips/hand)")
    for depth in range(lo, hi + 1):
        S = depth * 20
        p, q, expl = solve(E, valid, S, iters=a.iters)
        shove = float(p.mean())
        call = float(q.mean())
        print(f"{depth:>3} | {100 * shove:9.1f} | {100 * call:8.1f} | {expl:.4f}")
        result["depths"][depth] = {"shove": class_table(p), "call": class_table(q),
                                   "shove_pct": shove, "call_pct": call, "exploitability": expl}
    Path(a.out).write_text(json.dumps(result))
    print(f"-> {a.out}")


if __name__ == "__main__":
    main()
