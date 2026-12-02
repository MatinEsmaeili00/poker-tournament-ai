"""
Where does a bot win and lose its chips? Runs matches in-process and records every hero
decision that risks a big part of the stack (>= 40% of the chips it owned at hand start).

    python -m bench.analyze_hero --hero apex --matches 300

Prints: bust causes (the decision that put the stack at risk in hands that busted the hero),
the equity distribution of big-risk decisions, and win rate of those hands.
"""

import argparse
import random
from collections import Counter, defaultdict

from arena.match import MatchConfig, MatchRunner
from arena.registry import make_bot

POOL = "v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,stab_bot"


class Spy:
    """Wraps a bot and records big decisions."""

    def __init__(self, bot):
        self.bot = bot
        self.player_id = bot.player_id
        self.strategy = bot.strategy
        self.wants_broadcasts = True
        self.records = []
        self.hand_start = {}

    def observe(self, payload):
        me = next(p for p in payload["players"] if p["id"] == self.player_id)
        key = payload["hand_number"]
        if payload["phase"] == "PREFLOP" and key not in self.hand_start:
            self.hand_start[key] = me["stack"] + me["bet"]
        if self.bot.wants_broadcasts:
            self.bot.observe(payload)

    def decide(self, payload):
        me = next(p for p in payload["players"] if p["id"] == self.player_id)
        action, amount = self.bot.decide(payload)
        start = self.hand_start.get(payload["hand_number"], me["stack"] + me["bet"])
        to_call = max(payload["current_bet"] - me["bet"], 0)
        risk = (amount - me["bet"]) if action == "raise" else (min(to_call, me["stack"]) if action == "call" else 0)
        info = getattr(getattr(self.bot, "bot", None), "last_info", {}) or {}
        if risk >= 0.4 * max(start, 1):
            n_live = sum(1 for p in payload["players"] if p["id"] != self.player_id and not p["folded"] and p["hole_cards"])
            self.records.append({"hand": payload["hand_number"], "phase": payload["phase"], "action": action,
                                 "risk": risk, "start": start, "facing": to_call, "pot": payload["pot"],
                                 "eq": info.get("eq"), "opps": n_live, "match_hand": payload["hand_number"]})
        return action, amount

    def close(self):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hero", default="apex")
    ap.add_argument("--pool", default=POOL)
    ap.add_argument("--matches", type=int, default=200)
    ap.add_argument("--seed", type=int, default=5)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    pool = a.pool.split(",")
    big, busts, outcomes = [], Counter(), defaultdict(list)
    wins = 0.0
    for m in range(a.matches):
        names = [rng.choice(pool) for _ in range(5)]
        seat = m % 6
        lineup = names[:seat] + [a.hero] + names[seat:]
        bots = [make_bot(n, f"S{i}", seed=m * 10 + i) for i, n in enumerate(lineup)]
        spy = Spy(bots[seat])
        bots[seat] = spy
        result = MatchRunner(bots, MatchConfig()).play(a.seed * 100000 + m)
        hero = result.seats[seat]
        wins += hero.win_share
        for r in spy.records:
            r["busted_match"] = hero.busted
            big.append(r)
        if hero.busted and spy.records:
            last = spy.records[-1]
            kind = f"{last['phase']} {last['action']}{' (facing bet)' if last['facing'] else ''}"
            busts[kind] += 1
    print(f"hero {a.hero}: win rate {wins / a.matches:.3f} over {a.matches} matches; {len(big)} big-risk decisions")
    print("\nlast big-risk decision in matches the hero busted:")
    for k, v in busts.most_common():
        print(f"  {k:<32} {v}")
    print("\nbig-risk decisions by street/action: count, mean equity (vs current ranges), mean opponents")
    groups = defaultdict(list)
    for r in big:
        groups[(r["phase"], r["action"], r["facing"] > 0)].append(r)
    for k, rs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        eqs = [r["eq"] for r in rs if r["eq"] is not None]
        print(f"  {k[0]:<8} {k[1]:<6} facing={k[2]!s:<5} n={len(rs):<5} eq={sum(eqs) / max(len(eqs), 1):.3f} "
              f"opps={sum(r['opps'] for r in rs) / len(rs):.2f} early(<30)={sum(r['hand'] < 30 for r in rs)}")


if __name__ == "__main__":
    main()
