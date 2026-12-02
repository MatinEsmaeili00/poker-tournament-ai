"""
Opponent-model priors from a Hugging Face BOT population: optimatechlabs/signed-poker-hands-10m
(CC-BY-4.0; "OptimaTech Labs and Appently, Signed Poker Hands 10M (2026)").

Five house bots (Brann, Sable, Mara, Odile, Pip) at one table, 100 big blinds, every hole card,
action and result. E9 showed that HUMAN data (Pluribus, HandHQ) describes a different population
from student bots and costs 7.8 pp; this dataset is the closest bot population on Hugging Face.

Format (checked: chips balance in 100% of hands with this reading): `button` is the dealer
seat, small blind = next seat, big blind = the one after; blinds are not in `actions`;
`street` 0..3; `act` fold/check/call/bet/raise/all-in; for bet/raise/all-in `amount_micro`
is the street total ("raise to"), for call it is the chips added.

Each hand is converted to the PHH action strings that train/hf_priors.replay_hand already
replays, so the statistics are computed by exactly the same code as E9.

    python -m train.hf_bots data/hf/optimatech/hands --out models/priors_hf_bots.json
"""

import argparse
import glob
import gzip
import json
from collections import defaultdict
from pathlib import Path

from .hf_priors import fit, replay_hand

SB, BB = 10000, 20000


def convert(hand):
    """-> (actions in PHH notation, blinds, stacks, player names) in small-blind-first order."""
    seats = {s["seat"]: s for s in hand["seats"]}
    order = sorted(seats)
    n = len(order)
    if n < 2 or hand["button"] not in seats:
        return None
    b = order.index(hand["button"])
    first = (b + 1) % n if n > 2 else b          # heads-up: the button posts the small blind
    rotated = order[first:] + order[:first]
    index = {seat: i + 1 for i, seat in enumerate(rotated)}
    blinds = [float(SB), float(BB)] + [0.0] * (n - 2)
    stacks = [float(seats[s]["start_micro"]) for s in rotated]
    names = [seats[s]["bot_name"] for s in rotated]
    actions = []
    street = 0
    bet = {s: 0 for s in order}
    bet[rotated[0]], bet[rotated[1]] = SB, BB
    current = BB
    for a in hand["actions"]:
        if a["street"] != street:
            street = a["street"]
            actions.append("d db ??????")
            bet = {s: 0 for s in order}
            current = 0
        s, act, amount = a["seat"], a["act"], a["amount_micro"]
        p = f"p{index[s]}"
        if act == "fold":
            actions.append(f"{p} f")
        elif act in ("check", "call"):
            actions.append(f"{p} cc")
            bet[s] += amount
        elif act in ("bet", "raise", "all-in"):
            if amount <= current:                 # an all-in that only calls (or calls short)
                actions.append(f"{p} cc")
                bet[s] = max(bet[s], amount)
            else:
                actions.append(f"{p} cbr {amount}")
                bet[s] = amount
                current = amount
    return actions, blinds, stacks, names


def per_player_summary(stats):
    out = {}
    for sit, per in stats["agg"].items():
        for who, (hits, trials) in per.items():
            out.setdefault(who, {})[sit] = round(hits / trials, 3) if trials else None
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", help="folder with bat_*.jsonl.gz files")
    ap.add_argument("--max-hands", type=int, default=200000)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    stats = {"agg": defaultdict(lambda: defaultdict(lambda: [0, 0])), "cont": defaultdict(list)}
    hands = 0
    for path in sorted(glob.glob(str(Path(a.folder) / "*.jsonl.gz"))):
        with gzip.open(path, "rt") as f:
            for line in f:
                if hands >= a.max_hands:
                    break
                converted = convert(json.loads(line))
                if converted is None:
                    continue
                actions, blinds, stacks, names = converted
                replay_hand(actions, blinds, stacks, names, stats)
                hands += 1
        if hands >= a.max_hands:
            break
    priors = fit(stats)
    priors["source"] = {"dataset": "optimatechlabs/signed-poker-hands-10m (CC-BY-4.0)",
                        "credit": "OptimaTech Labs and Appently, Signed Poker Hands 10M (2026)", "hands": hands}
    priors["per_bot_aggression"] = per_player_summary(stats)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(priors, indent=1))
    print(json.dumps({k: v for k, v in priors.items()}, indent=1))


if __name__ == "__main__":
    main()
