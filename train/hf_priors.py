"""
Opponent-model priors from Hugging Face hand histories (takara-ai/poker_hands, CC-BY-4.0).

The dataset stores hands in PHH notation: "d dh p3 AdAc" (deal hole cards), "p3 cbr 225"
(bet/raise to 225 on this street), "p4 cc" (check/call), "p4 f" (fold), "d db 9d7h6s" (board),
"p2 sm 7d6h" (show). We replay the betting of every no-limit hold'em hand and record exactly
the statistics Apex's opponent model learns, in the same situations:

  aggression: pf_open, pf_raised, pf_reraised, post_open, post_facing, post_reraised
  continue  : P(call or raise | price) in pf_open, pf_raised, pf_reraised, post, post_reraised

The output has the same format as train/fit_priors.py (usable as Config.priors), so the
experiment "human / Pluribus priors vs bot-population priors" is one flag.

    python -m train.hf_priors data/hf/poker_hands/train-00000.parquet --source pluribus --out models/priors_hf_pluribus.json
"""

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

from apex.opponents import CONTINUE_PRIORS, PRICE_CENTER

from .fit_priors import fit_logistic_alpha

AGG = ("pf_open", "pf_raised", "pf_reraised", "post_open", "post_facing", "post_reraised")
CONT = ("pf_open", "pf_raised", "pf_reraised", "post", "post_reraised")


def parse_list(text):
    if isinstance(text, list):
        return text
    try:
        return json.loads(text.replace("'", '"'))
    except Exception:
        return None


def replay_hand(actions, blinds, stacks, players, stats):
    n = len(blinds)
    bet = list(blinds)
    contrib = list(blinds)
    left = [stacks[i] - blinds[i] for i in range(n)]
    big = max(blinds)
    current = big
    street = 0
    raisers = set()
    for a in actions:
        parts = a.split()
        if not parts:
            continue
        if parts[0] == "d":
            if parts[1] == "db":
                street += 1
                bet = [0.0] * n
                current = 0.0
                raisers = set()
            continue
        if len(parts) < 2 or not parts[0].startswith("p"):
            continue
        try:
            p = int(parts[0][1:]) - 1
        except ValueError:
            continue
        act = parts[1]
        if act not in ("f", "cc", "cbr") or p >= n:
            continue
        to_call = max(current - bet[p], 0.0)
        pot = sum(contrib)
        price = to_call / (pot + to_call) if to_call > 0 else 0.0
        reraised = p in raisers
        if street == 0:
            sit = "pf_reraised" if reraised else ("pf_open" if current <= big else "pf_raised")
            resp = sit
        elif to_call > 0:
            sit = "post_reraised" if reraised else "post_facing"
            resp = "post_reraised" if reraised else "post"
        else:
            sit = "post_open"
            resp = None
        who = players[p] if p < len(players) else str(p)
        stats["agg"][sit][who][1] += 1
        if act == "cbr":
            stats["agg"][sit][who][0] += 1
        if to_call > 0 and resp is not None:
            stats["cont"][resp].append((min(max(price, 0.0), 0.6), 0.0 if act == "f" else 1.0))
        if act == "cc":
            pay = min(to_call, left[p])
            bet[p] += pay
            contrib[p] += pay
            left[p] -= pay
        elif act == "cbr":
            try:
                target = float(parts[2])
            except (IndexError, ValueError):
                continue
            add = max(target - bet[p], 0.0)
            bet[p] = target
            contrib[p] += add
            left[p] -= add
            current = max(current, target)
            raisers.add(p)


def fit(stats):
    priors = {"aggression": {}, "continue": {}}
    for sit in AGG:
        per = stats["agg"][sit]
        hits = np.array([v[0] for v in per.values()], float)
        trials = np.array([v[1] for v in per.values()], float)
        if trials.sum() < 20:
            continue
        mean = hits.sum() / trials.sum()
        keep = trials >= 20
        strength = 8.0
        if keep.sum() >= 5:
            rates = hits[keep] / trials[keep]
            noise = np.mean(mean * (1 - mean) / trials[keep])
            var_between = max(rates.var() - noise, 1e-4)
            strength = float(np.clip(mean * (1 - mean) / var_between - 1, 2, 40))
        priors["aggression"][sit] = [round(float(mean), 4), round(strength, 2), int(trials.sum())]
    for sit in CONT:
        obs = stats["cont"][sit]
        alpha = fit_logistic_alpha(obs)
        if alpha is None or len(obs) < 20:
            priors["continue"][sit] = list(CONTINUE_PRIORS[sit]) + [0]
        else:
            priors["continue"][sit] = [PRICE_CENTER, round(1 / (1 + math.exp(-alpha)), 4), len(obs)]
    return priors


def main(argv=None):
    import pyarrow.parquet as pq
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--source", default="pluribus", help="source_file prefix: pluribus, handhq, wsop")
    ap.add_argument("--seats", type=int, default=6)
    ap.add_argument("--max-hands", type=int, default=200000)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    stats = {"agg": defaultdict(lambda: defaultdict(lambda: [0, 0])), "cont": defaultdict(list)}
    hands = 0
    for path in a.paths:
        t = pq.read_table(path, columns=["variant", "source_file", "seat_count", "actions", "blinds_or_straddles",
                                         "starting_stacks", "players"])
        cols = {c: t.column(c).to_pylist() for c in t.column_names}
        for i in range(t.num_rows):
            if hands >= a.max_hands:
                break
            src = cols["source_file"][i] or ""
            if not src.startswith(a.source) or cols["variant"][i] != "NT":
                continue
            blinds = parse_list(cols["blinds_or_straddles"][i])
            stacks = parse_list(cols["starting_stacks"][i])
            actions = parse_list(cols["actions"][i])
            players = parse_list(cols["players"][i]) or []
            if not blinds or not stacks or not actions or len(blinds) != a.seats:
                continue
            replay_hand(actions, [float(x) for x in blinds], [float(x) for x in stacks], players, stats)
            hands += 1
    priors = fit(stats)
    priors["source"] = {"dataset": "takara-ai/poker_hands (CC-BY-4.0)", "subset": a.source, "hands": hands}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(priors, indent=1))
    print(json.dumps(priors, indent=1))


if __name__ == "__main__":
    main()
