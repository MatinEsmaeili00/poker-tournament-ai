"""
E17: how much does each opponent's action say about his cards? For every bet, raise, call and
check an opponent makes, find where his REAL hand (visible in the arena only) sat in the range
the hero's tracker held at that moment, and compare with the cut the tracker assumed.

    python -m bench.bet_honesty --pool v1,v2,gavin,nit,... --players 6 --matches 300 --seed 7831
    python -m bench.bet_honesty --field gavin --players 2 --matches 100

--dump writes every row with the opponent's VPIP/PFR estimate, players in the hand and the number of
observations behind f (for train/fit_bluff_read.py).

Columns: f = the frequency the tracker used (the action keeps the top f of the range);
share below cut = real hands below the top f; implied noise = that share / (1 - f) (0 = the action
always comes from the top f, 1 = independent of the cards); mean percentile of the real hands.
"""

import argparse
import multiprocessing as mp
import random
from collections import defaultdict

import numpy as np

import apex.tracker as T
from apex.cards import COMBO_INDEX, PREFLOP_PERCENTILE
from arena.match import MatchConfig
from arena.registry import make_bot
from arena.tournament import build_jobs
from bench import leaks

CUR = {}
_original = T.Tracker._record


def _hooked(self, hand, pid, street, action, facing, price, level_before, board):
    eng = CUR.get("engine")
    w = hand.ranges.get(pid)
    if eng is not None and w is not None and action in ("raise", "call", "check") and self.me == CUR["hero"]:
        model = self.model(pid)
        reraised = pid in hand.street_raisers.get(street, ())
        if street == "PREFLOP":
            situation = "pf_reraised" if reraised else ("pf_open" if level_before <= hand.big_blind else "pf_raised")
            response = situation
        else:
            situation = "post_reraised" if (reraised and facing > 0) else ("post_facing" if facing > 0 else "post_open")
            response = "post_reraised" if (reraised and facing > 0) else "post"
        absolute = self.pf_absolute and street == "PREFLOP" and not reraised
        u = PREFLOP_PERCENTILE if absolute else T.percentiles(w, board)
        hole = sorted(leaks.card_int(c) for c in eng.players[pid].hole_cards)
        real = float(u[COMBO_INDEX[tuple(hole)]])
        if action == "raise":
            f = model.aggression_frequency(situation)
        elif action == "call":
            f = model.continue_probability(response, price)
        else:
            f = 1 - model.aggression_frequency(situation)
        players = sum(1 for q in eng.players.values() if q.hole_cards and not q.folded)
        trials = model.aggression[situation].trials
        CUR["rows"].append((CUR["strategy"][pid], street, situation, action, f, real,
                            model.vpip.mean, model.pfr.mean, players, trials))
    return _original(self, hand, pid, street, action, facing, price, level_before, board)


class _Runner(leaks.LeakRunner):
    def _turn(self, engine, bot):
        CUR["engine"] = engine
        return super()._turn(engine, bot)

    def _broadcast(self, engine):
        CUR["engine"] = engine
        return super()._broadcast(engine)


def _job(args):
    lineup, seed, cfg, series, hero_seat = args
    T.Tracker._record = _hooked
    random.seed(seed)
    bots = [make_bot(n, f"S{i}", seed=seed * 101 + i) for i, n in enumerate(lineup)]
    CUR.update(rows=[], hero=f"S{hero_seat}", strategy={b.player_id: b.strategy for b in bots})
    _Runner(bots, MatchConfig(**cfg), f"S{hero_seat}").play(seed * 1000)
    return CUR["rows"]


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--field")
    p.add_argument("--pool")
    p.add_argument("--royale")
    p.add_argument("--players", type=int, default=6)
    p.add_argument("--matches", type=int, default=100)
    p.add_argument("--seed", type=int, default=7831)
    p.add_argument("--hero", default="apex_final")
    p.add_argument("--min-n", type=int, default=30)
    p.add_argument("--dump", help="also write every row (JSON lines) for fitting the bluff read (train/fit_bluff_read.py)")
    a = p.parse_args(argv)
    a.series = 1
    a.cfg = MatchConfig()
    with mp.get_context("fork").Pool() as pool:
        rows = [x for out in pool.imap_unordered(_job, build_jobs(a)) for x in out]
    if a.dump:
        import json
        with open(a.dump, "w") as fh:
            for r in rows:
                fh.write(json.dumps(dict(zip(("who", "street", "situation", "action", "f", "real", "vpip", "pfr",
                                              "players", "trials"), r))) + "\n")
    groups = defaultdict(list)
    for who, street, situation, action, f, real, *_ in rows:
        groups[(who, "preflop" if street == "PREFLOP" else "postflop", situation, action)].append((f, real))
    print("| opponent | street | situation | action | n | f | share below cut | implied noise | mean percentile |")
    print("|---|---|---|---|---:|---:|---:|---:|---:|")
    for key in sorted(groups):
        v = groups[key]
        if len(v) < a.min_n:
            continue
        f = np.array([x[0] for x in v])
        real = np.array([x[1] for x in v])
        below = float((real < 1 - f).mean())
        print(f"| {' | '.join(key)} | {len(v)} | {f.mean():.2f} | {below:.2f} | "
              f"{below / max(float((1 - f).mean()), 1e-6):.2f} | {real.mean():.2f} |")


if __name__ == "__main__":
    main()
