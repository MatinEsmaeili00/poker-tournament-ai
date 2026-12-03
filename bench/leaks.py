"""
Find WHY the hero loses: replay arena matches and judge every hero decision against the
opponents' REAL cards (visible here because the arena runs the engine; the bot itself never
sees them, this is a measurement only).

    python -m bench.leaks --hero apex_final --field gavin --players 2 --matches 400 --seed 7701 \
        --out results/e17/leaks_hu_gavin.json
    python -m bench.leaks --hero apex_final --field gavin,v2,v1,nit,maniac --matches 400 --seed 7702

For each decision facing a bet it stores: street, price (to_call / (pot + to_call)), the action,
the equity the bot BELIEVED it had (its range model, last_info["eq"]) and the equity it REALLY had
against the hands the opponents held (Monte Carlo over the remaining board). From those:

  * over-folding:   folds although the real equity beat the price ("bad folds"), and the chips
                    those folds gave up  (real_eq * (pot + call) - call, if positive)
  * over-calling:   calls although the real equity was below the price
  * range bias:     mean believed equity - mean real equity. Negative = the bot thinks the
                    bettor is stronger than he is (it reads bluffs as value).
  * chip flow:      chips per 100 hands won/lost in hands with and without a showdown.
  * our own bluffs: every bet/raise the hero makes, split by its REAL equity at that moment
                    (< 0.33 = bluff, 0.33-0.50 = thin/semi-bluff, >= 0.50 = value), with how often
                    the hand was then won without a showdown and the hand's chip result.

Everything is grouped by the type of the opponent who made the bet. The call-vs-fold chip
estimate ignores later streets, so it is an indicator, not an exact EV.
"""

import argparse
import json
import math
import multiprocessing as mp
import os
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

import apex_core

from arena.match import MatchConfig, MatchRunner
from arena.registry import make_bot
from arena.tournament import build_jobs

EQ_SAMPLES = 1500


def card_int(card):
    return (card.rank - 2) * 4 + ("hearts", "diamonds", "clubs", "spades").index(card.suit.value
                                                                                  if hasattr(card.suit, "value")
                                                                                  else card.suit)


def real_equity(hero, board, opp_holes, seed):
    if not opp_holes:
        return 1.0
    from apex.cards import COMBO_INDEX
    weights = np.zeros((len(opp_holes), 1326), dtype=np.float32)
    for i, (a, b) in enumerate(opp_holes):
        weights[i, COMBO_INDEX[(min(a, b), max(a, b))]] = 1.0
    my, opp, _ = apex_core.simulate(list(hero), list(board), weights, EQ_SAMPLES, seed, 1)
    my = my.astype(np.int64)
    opp = opp.astype(np.int64)
    best = opp.max(axis=1)
    ties = (opp == best[:, None]).sum(axis=1)
    share = np.where(my > best, 1.0, np.where(my == best, 1.0 / (ties + 1), 0.0))
    return float(share.mean())


class LeakRunner(MatchRunner):
    def __init__(self, bots, cfg, hero_id):
        super().__init__(bots, cfg)
        self.hero_id = hero_id
        self.strategy = {b.player_id: b.strategy for b in bots}
        self.decisions = []
        self.hands = []
        self._hand = None

    def _broadcast(self, engine):
        super()._broadcast(engine)
        hero = engine.players.get(self.hero_id)
        if hero is None:
            return
        h = engine.hand_number
        if self._hand is None or self._hand["hand"] != h or self._hand["match"] != id(engine):
            self._close(engine)
            pl = {pid: p.profit_loss for pid, p in engine.players.items()}
            self._hand = {"match": id(engine), "hand": h, "pl": pl, "showdown": False,
                          "dealt": bool(hero.hole_cards), "players": sum(1 for p in engine.players.values() if p.hole_cards)}
        if engine.phase == "SHOWDOWN":
            self._hand["showdown"] = True
        self._hand["folded"] = hero.folded
        self._engine = engine

    def _close(self, engine):
        hand = self._hand
        if hand is None or not hand["dealt"]:
            return
        eng = self._engine
        delta = {pid: p.profit_loss - hand["pl"].get(pid, 0) for pid, p in eng.players.items()}
        hand_out = {"delta": delta[self.hero_id], "showdown": hand["showdown"], "folded": hand.get("folded", False),
                    "players": hand["players"], "hand": hand["hand"]}
        # who took our chips / whose chips we took, by strategy
        my = delta[self.hero_id]
        others = {pid: d for pid, d in delta.items() if pid != self.hero_id}
        if my < 0:
            won = {pid: d for pid, d in others.items() if d > 0}
            total = sum(won.values())
            hand_out["flow"] = {self.strategy[pid]: my * d / total for pid, d in won.items()} if total else {}
        elif my > 0:
            lost = {pid: -d for pid, d in others.items() if d < 0}
            total = sum(lost.values())
            hand_out["flow"] = {self.strategy[pid]: my * d / total for pid, d in lost.items()} if total else {}
        else:
            hand_out["flow"] = {}
        self.hands.append(hand_out)
        self._hand = None

    def finish(self):
        if self._hand is not None:
            self._close(self._engine)

    def _turn(self, engine, bot):
        if bot.player_id != self.hero_id:
            return super()._turn(engine, bot)
        me = engine.players[self.hero_id]
        to_call = max(engine.current_bet - me.bet, 0)
        payload = self._snapshot(engine, self.hero_id)
        pot = payload["pot"]
        alive = [pid for pid, p in engine.players.items()
                 if pid != self.hero_id and p.hole_cards and not p.folded]
        bettor = None
        if to_call > 0:
            top = [pid for pid in alive if engine.players[pid].bet == engine.current_bet]
            bettor = self.strategy[top[0]] if top else None
        hero = [card_int(c) for c in me.hole_cards]
        board = [card_int(c) for c in engine.community_cards]
        holes = [[card_int(c) for c in engine.players[pid].hole_cards] for pid in alive]
        row = {"street": engine.phase, "to_call": to_call, "pot": pot,
               "price": to_call / (pot + to_call) if to_call > 0 else 0.0,
               "stack": me.stack, "n_opp": len(alive), "bettor": bettor,
               "opps": sorted(self.strategy[p] for p in alive),
               "real_eq": real_equity(hero, board, holes, random.getrandbits(62)),
               "hand": engine.hand_number, "raised": engine.current_bet > engine.big_blind}
        captured = {}
        decide = bot.decide

        def spy(p):
            out = decide(p)
            captured["a"] = out
            return out
        bot.decide = spy
        try:
            super()._turn(engine, bot)
        finally:
            del bot.decide
        action, amount = captured.get("a", ("fold", 0))
        info = getattr(getattr(bot, "bot", None), "last_info", {}) or {}
        row.update(action=action, amount=int(amount or 0), est_eq=info.get("eq"))
        self.decisions.append(row)


def _job(args):
    lineup, seed, cfg_dict, series, hero_seat = args
    random.seed(seed * 7919 + 17)
    bots = [make_bot(name, f"S{i}", seed=seed * 101 + i) for i, name in enumerate(lineup)]
    runner = LeakRunner(bots, MatchConfig(**cfg_dict), f"S{hero_seat}")
    try:
        result = runner.play(seed * 1000)
        runner.finish()
    finally:
        for b in bots:
            b.close()
    hero = result.seats[hero_seat]
    return {"win": hero.win_share, "net": hero.net, "decisions": runner.decisions, "hands": runner.hands}


def fold_value(r):
    return max(0.0, r["real_eq"] * (r["pot"] + r["to_call"]) - r["to_call"])


def call_loss(r):
    return max(0.0, r["to_call"] - r["real_eq"] * (r["pot"] + r["to_call"]))


BLUFF_BUCKETS = (("bluff (real eq < 0.33)", 0.0, 0.33), ("thin / semi-bluff (0.33-0.50)", 0.33, 0.50),
                 ("value (>= 0.50)", 0.50, 1.01))


def own_bets(results, n_hands):
    """The hero's own bets and raises, judged by real equity: how often it bluffs and whether it pays."""
    rows = []
    for r in results:
        by_hand = {h.get("hand"): h for h in r["hands"]}
        for d in r["decisions"]:
            if d["action"] == "raise" and d["street"] != "PREFLOP":
                h = by_hand.get(d["hand"])
                if h is not None:
                    rows.append((d, h))
    lines = ["## Our own postflop bets and raises (judged by the real cards)", "",
             "| kind | per 100 hands | share of our bets | believed eq | real eq | hand won without showdown "
             "| mean hand result (chips) | heads-up: won without showdown |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for label, lo, hi in BLUFF_BUCKETS:
        g = [(d, h) for d, h in rows if lo <= d["real_eq"] < hi]
        if not g:
            continue
        est = [d["est_eq"] for d, _ in g if d["est_eq"] is not None]
        won = [h for _, h in g if h["delta"] > 0 and not h["showdown"]]
        hu = [(d, h) for d, h in g if d["n_opp"] == 1]
        hu_won = [h for _, h in hu if h["delta"] > 0 and not h["showdown"]]
        lines.append(f"| {label} | {100 * len(g) / max(n_hands, 1):.1f} | {100 * len(g) / max(len(rows), 1):.0f}% | "
                     f"{sum(est) / max(len(est), 1):.2f} | {sum(d['real_eq'] for d, _ in g) / len(g):.2f} | "
                     f"{100 * len(won) / len(g):.0f}% | {sum(h['delta'] for _, h in g) / len(g):+.0f} | "
                     f"{100 * len(hu_won) / max(len(hu), 1):.0f}% of {len(hu)} |")
    # deliberate bluffs (we knew we were behind) vs wrong bluffs (we thought we were ahead or close)
    lines += ["", "| our bets with real eq < 0.33 | n | believed eq | real eq | won without showdown | mean hand result |",
              "|---|---:|---:|---:|---:|---:|"]
    weak = [(d, h) for d, h in rows if d["real_eq"] < 0.33 and d["est_eq"] is not None]
    for label, lo, hi in (("deliberate bluff (believed eq < 0.33)", 0.0, 0.33),
                          ("wrong bluff: thought it was close (0.33-0.50)", 0.33, 0.50),
                          ("wrong bluff: thought it was value (>= 0.50)", 0.50, 1.01)):
        g = [(d, h) for d, h in weak if lo <= d["est_eq"] < hi]
        if g:
            won = [h for _, h in g if h["delta"] > 0 and not h["showdown"]]
            lines.append(f"| {label} | {len(g)} | {sum(d['est_eq'] for d, _ in g) / len(g):.2f} | "
                         f"{sum(d['real_eq'] for d, _ in g) / len(g):.2f} | {100 * len(won) / len(g):.0f}% | "
                         f"{sum(h['delta'] for _, h in g) / len(g):+.0f} |")
    # who folds to our bluffs (heads-up bluffs, by the opponent's type)
    by_opp = defaultdict(list)
    for d, h in rows:
        if d["real_eq"] < 0.33 and d["n_opp"] == 1:
            by_opp[d["opps"][0]].append(h)
    if by_opp:
        lines += ["", "| heads-up bluff against | bluffs | he folded (we won without showdown) | mean hand result |",
                  "|---|---:|---:|---:|"]
        for k, hs in sorted(by_opp.items(), key=lambda kv: -len(kv[1])):
            won = [h for h in hs if h["delta"] > 0 and not h["showdown"]]
            lines.append(f"| {k} | {len(hs)} | {100 * len(won) / len(hs):.0f}% | {sum(h['delta'] for h in hs) / len(hs):+.0f} |")
    return lines + [""]


def report(results, label=""):
    lines = [f"# Leak report {label}", ""]
    n = len(results)
    wins = sum(r["win"] for r in results)
    hands = [h for r in results for h in r["hands"]]
    decisions = [d for r in results for d in r["decisions"]]
    lines.append(f"{n} matches, hero win rate {100 * wins / n:.1f}%, {len(hands)} hands dealt, "
                 f"{len(decisions)} decisions")
    lines.append("")
    # chip flow
    sd = [h["delta"] for h in hands if h["showdown"] and not h["folded"]]
    nsd = [h["delta"] for h in hands if not (h["showdown"] and not h["folded"])]
    per100 = lambda xs: 100 * sum(xs) / max(len(hands), 1)
    lines += ["## Chip flow (chips per 100 hands)", "",
              "| | chips/100 |", "|---|---:|",
              f"| hands we took to showdown | {per100(sd):+.0f} |",
              f"| hands without our showdown (we or they folded) | {per100(nsd):+.0f} |",
              f"| total | {per100(sd + nsd):+.0f} |", ""]
    flow = defaultdict(float)
    for h in hands:
        for k, v in h["flow"].items():
            flow[k] += v
    lines += ["| net chips per match from/to | chips |", "|---|---:|"]
    for k, v in sorted(flow.items(), key=lambda kv: kv[1]):
        lines.append(f"| {k} | {v / n:+.1f} |")
    lines.append("")
    # facing a bet
    for title, pred in (("Preflop, facing a raise", lambda d: d["street"] == "PREFLOP" and d["to_call"] > 0
                         and d["raised"]),
                        ("Postflop, facing a bet", lambda d: d["street"] != "PREFLOP" and d["to_call"] > 0)):
        rows = [d for d in decisions if pred(d)]
        groups = defaultdict(list)
        for d in rows:
            groups[d["bettor"]].append(d)
            groups["ALL"].append(d)
        lines += [f"## {title}", "",
                  "| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | "
                  "chips given up by folds /100h | bad calls | chips lost by calls /100h |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for key in sorted(groups, key=lambda k: (k != "ALL", str(k))):
            g = groups[key]
            m = len(g)
            folds = [d for d in g if d["action"] == "fold"]
            calls = [d for d in g if d["action"] == "call"]
            raises = [d for d in g if d["action"] == "raise"]
            est = [d["est_eq"] for d in g if d["est_eq"] is not None]
            real = [d["real_eq"] for d in g if d["est_eq"] is not None]
            bias = (sum(est) - sum(real)) / len(est) if est else float("nan")
            bad_f = [d for d in folds if d["real_eq"] > d["price"]]
            bad_c = [d for d in calls if d["real_eq"] < d["price"]]
            lines.append(
                f"| {key} | {m} | {100 * len(folds) / m:.0f}% | {100 * len(calls) / m:.0f}% | {100 * len(raises) / m:.0f}% "
                f"| {sum(d['price'] for d in g) / m:.2f} | {sum(est) / max(len(est), 1):.2f} | "
                f"{sum(real) / max(len(real), 1):.2f} | {bias:+.3f} | {100 * len(bad_f) / max(len(folds), 1):.0f}% of folds "
                f"| {100 * sum(fold_value(d) for d in folds) / max(len(hands), 1):.0f} "
                f"| {100 * len(bad_c) / max(len(calls), 1):.0f}% of calls "
                f"| {100 * sum(call_loss(d) for d in calls) / max(len(hands), 1):.0f} |")
        lines.append("")
        # by street (postflop) / by price bucket
        if title.startswith("Postflop"):
            lines += ["| street / price | n | fold | real eq of folded hands | price | bad folds |",
                      "|---|---:|---:|---:|---:|---:|"]
            for street in ("FLOP", "TURN", "RIVER"):
                for lo, hi in ((0, 0.25), (0.25, 0.34), (0.34, 1.0)):
                    g = [d for d in rows if d["street"] == street and lo <= d["price"] < hi]
                    if not g:
                        continue
                    folds = [d for d in g if d["action"] == "fold"]
                    bad = [d for d in folds if d["real_eq"] > d["price"]]
                    lines.append(f"| {street} {lo:.2f}-{hi:.2f} | {len(g)} | {100 * len(folds) / len(g):.0f}% | "
                                 f"{sum(d['real_eq'] for d in folds) / max(len(folds), 1):.2f} | "
                                 f"{sum(d['price'] for d in g) / len(g):.2f} | {100 * len(bad) / max(len(folds), 1):.0f}% |")
            lines.append("")
    lines += own_bets(results, len(hands))
    # unopened: how often we bet, and believed vs real equity when we check/bet
    rows = [d for d in decisions if d["to_call"] == 0]
    for street in ("PREFLOP", "FLOP", "TURN", "RIVER"):
        g = [d for d in rows if d["street"] == street]
        if not g:
            continue
        bets = [d for d in g if d["action"] == "raise"]
        est = [d["est_eq"] for d in g if d["est_eq"] is not None]
        real = [d["real_eq"] for d in g if d["est_eq"] is not None]
        lines.append(f"- {street} unopened: {len(g)} spots, bets {100 * len(bets) / len(g):.0f}%, "
                     f"believed eq {sum(est) / max(len(est), 1):.2f} vs real {sum(real) / max(len(real), 1):.2f}")
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--hero", required=True)
    p.add_argument("--field")
    p.add_argument("--pool")
    p.add_argument("--royale")
    p.add_argument("--matches", type=int, default=200)
    p.add_argument("--players", type=int, default=6)
    p.add_argument("--seed", type=int, default=7700)
    p.add_argument("--workers", type=int, default=os.cpu_count())
    p.add_argument("--label", default="")
    p.add_argument("--out")
    a = p.parse_args(argv)
    a.series = 1
    a.cfg = MatchConfig()
    jobs = build_jobs(a)
    start = time.time()
    with mp.get_context("fork").Pool(a.workers) as pool:
        results = list(pool.imap_unordered(_job, jobs, chunksize=1))
    text = report(results, a.label)
    print(text)
    print(f"({time.time() - start:.0f}s)", file=sys.stderr)
    if a.out:
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.with_suffix(".md").write_text(text)


if __name__ == "__main__":
    main()
