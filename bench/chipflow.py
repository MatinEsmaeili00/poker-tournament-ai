"""
Chip-weighted accounting: where does a bot win and lose its chips? Every hand the hero plays
is labelled by the street and action of the hero's LAST decision (plus whether it reached a
showdown); net chips are summed per label.

    python -m bench.chipflow --hero apex --pool v2 --matches 80
"""

import argparse
import random
from collections import defaultdict

from arena.match import MatchConfig, MatchRunner
from arena.registry import make_bot


class Ledger:
    def __init__(self, bot):
        self.bot, self.player_id, self.strategy = bot, bot.player_id, bot.strategy
        self.wants_broadcasts = True
        self.last = {}
        self.start = {}
        self.rows = defaultdict(lambda: [0, 0])

    def observe(self, payload):
        me = next(p for p in payload["players"] if p["id"] == self.player_id)
        h = payload["hand_number"]
        if payload["phase"] == "PREFLOP" and h not in self.start:
            self.start[h] = me["stack"] + me["bet"]
        if payload["phase"] == "WAITING" and h in self.start and h not in self.last.get("_done", set()):
            net = me["stack"] - self.start[h]
            label = self.last.get(h, "no decision (blinds only)")
            showdown = self.last.get(("sd", h), False)
            key = label + (" -> showdown" if showdown else "")
            self.rows[key][0] += net
            self.rows[key][1] += 1
            self.last.setdefault("_done", set()).add(h)
        if payload["phase"] == "SHOWDOWN":
            self.last[("sd", h)] = True
        if self.bot.wants_broadcasts:
            self.bot.observe(payload)

    def decide(self, payload):
        action, amount = self.bot.decide(payload)
        me = next(p for p in payload["players"] if p["id"] == self.player_id)
        facing = payload["current_bet"] > me["bet"]
        self.last[payload["hand_number"]] = f"{payload['phase']:<7} {action:<5}{' vs bet' if facing else ''}"
        return action, amount

    def close(self):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hero", default="apex")
    ap.add_argument("--pool", default="v2")
    ap.add_argument("--matches", type=int, default=80)
    ap.add_argument("--seed", type=int, default=3)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    pool = a.pool.split(",")
    total = defaultdict(lambda: [0, 0])
    for m in range(a.matches):
        names = [rng.choice(pool) for _ in range(5)]
        seat = m % 6
        lineup = names[:seat] + [a.hero] + names[seat:]
        bots = [make_bot(n, f"S{i}", seed=m * 10 + i) for i, n in enumerate(lineup)]
        bots[seat] = Ledger(bots[seat])
        MatchRunner(bots, MatchConfig()).play(a.seed * 100000 + m)
        for k, (chips, n) in bots[seat].rows.items():
            total[k][0] += chips
            total[k][1] += n
    print(f"{a.hero} vs {a.pool}: net chips by the hero's last decision in the hand")
    for k, (chips, n) in sorted(total.items(), key=lambda kv: kv[1][0]):
        print(f"  {k:<40} hands {n:>6}  net {chips:>+9}  per hand {chips / max(n, 1):>+8.1f}")


if __name__ == "__main__":
    main()
