"""
Generated opponent families: parametric bots that resemble plausible student bots.

Every instance draws its parameters from its seed, so a pool like "gen_eq,gen_chart" gives
a different opponent in every match (an effectively unlimited population). All decisions
are legal by construction (same guard as Apex: bounds, short all-in rule, no raise vs only
all-in players).

Families (TRAIN = used for tuning, TEST = held out for final validation):
  gen_eq       TRAIN  equity vs N random hands + thresholds (the most common student design)
  gen_chart    TRAIN  preflop top-X% chart, postflop made-hand percentile rules
  gen_shove    TRAIN  push/fold: shove top-X% preflop, rarely plays postflop
  gen_lag      TEST   loose-aggressive: wide opens, c-bets, barrels, bluffs
  gen_passive  TEST   weak-passive: calls a lot with pairs/draws, rarely raises
  gen_eq1      TEST   equity vs ONE random hand regardless of opponents (common bug), pot-odds caller
  gen_tilt     TEST   gen_eq that turns aggressive after losing big pots, plus random actions
"""

import random

import apex_core

from apex.cards import PREFLOP_PERCENTILE, COMBO_INDEX
from apex.state import read_table

from .botapi import ArenaBot


def _hole_index(hole):
    a, b = sorted(hole)
    return COMBO_INDEX[(a, b)]


class GenBot(ArenaBot):
    wants_broadcasts = False
    family = "gen"

    def __init__(self, player_id, seed=None):
        super().__init__(player_id, seed)
        self.rng = random.Random(seed)
        self.p = self.draw(self.rng)
        self.strategy = self.family
        self.acted = {}     # (hand, phase) -> current bet after our last action (short all-in rule)

    # -- helpers
    def draw(self, rng):
        return {}

    def ctx(self, payload):
        t = read_table(payload)
        me = t.seats[self.player_id]
        opps = [s for pid, s in t.seats.items() if pid != self.player_id and s.dealt and not s.folded]
        return t, me, opps

    def may_raise(self, t, me):
        if me.stack <= 0 or me.bet + me.stack <= t.current_bet:
            return False
        if not any(s.can_act for pid, s in t.seats.items() if pid != self.player_id):
            return False
        acted = self.acted.get((t.hand_number, t.phase))
        return not (acted is not None and acted > 0 and t.current_bet - acted < t.minimum_raise)

    def finish(self, t, me, action, target=0):
        to_call = max(t.current_bet - me.bet, 0)
        if action == "raise":
            if self.may_raise(t, me):
                high = me.bet + me.stack
                low = t.current_bet + t.minimum_raise
                target = high if high < low else max(low, min(int(target), high))
                if target > t.current_bet:
                    self.acted[(t.hand_number, t.phase)] = target
                    if len(self.acted) > 64:
                        self.acted.clear()
                    return "raise", int(target)
            action = "call" if to_call else "check"
        self.acted[(t.hand_number, t.phase)] = t.current_bet
        if action == "call" and not to_call:
            return "check", 0
        if action == "fold" and not to_call:
            return "check", 0
        if action == "check" and to_call:
            return "fold", 0
        return action, 0

    def equity(self, me, t, n_opp, sims=600):
        return apex_core.equity_vs_random(list(me.hole), list(t.board), max(1, n_opp), sims,
                                          self.rng.getrandbits(63))

    def strength(self, me, t):
        """Percentile (0..1) of our hand: preflop chart order, postflop made-hand + draws."""
        if not t.board:
            return float(PREFLOP_PERCENTILE[_hole_index(me.hole)])
        s = apex_core.board_strength(list(t.board))
        return float(min(1.0, s[_hole_index(me.hole)]))

    def decide(self, payload):
        t, me, opps = self.ctx(payload)
        try:
            return self.play(t, me, opps)
        except Exception:
            return self.finish(t, me, "check")


class EqBot(GenBot):
    """Monte Carlo equity vs N random hands with thresholds (like the team's v1 / mirror)."""
    family = "gen_eq"

    def draw(self, r):
        return {"open_eq": r.uniform(0.45, 0.8), "raise_eq": r.uniform(0.5, 0.75),
                "fold_margin": r.uniform(-0.12, 0.05), "call_margin": r.uniform(0.0, 0.12),
                "bet": r.choice([0.5, 0.66, 0.75, 1.0]), "allin_eq": r.uniform(0.7, 0.95),
                "vs_one": r.random() < 0.25, "noise": r.uniform(0.0, 0.08)}

    def play(self, t, me, opps):
        p = self.p
        n = 1 if p["vs_one"] else len(opps)
        eq = self.equity(me, t, n)
        to_call = max(t.current_bet - me.bet, 0)
        if self.rng.random() < p["noise"]:
            return self.finish(t, me, self.rng.choice(["call", "raise", "fold"]),
                               t.current_bet + int(p["bet"] * t.pot) + t.minimum_raise)
        if eq > p["allin_eq"]:
            return self.finish(t, me, "raise", me.bet + me.stack)
        if to_call == 0:
            if eq > p["open_eq"]:
                return self.finish(t, me, "raise", t.current_bet + max(t.minimum_raise, int(p["bet"] * t.pot)))
            return self.finish(t, me, "check")
        margin = eq - to_call / (t.pot + to_call)
        if margin < p["fold_margin"]:
            return self.finish(t, me, "fold")
        if margin > p["call_margin"] and eq > p["raise_eq"]:
            return self.finish(t, me, "raise", t.current_bet + int(p["bet"] * (t.pot + to_call)))
        return self.finish(t, me, "call")


class ChartBot(GenBot):
    family = "gen_chart"

    def draw(self, r):
        return {"open_top": r.uniform(0.12, 0.45), "threebet_top": r.uniform(0.03, 0.10),
                "call_top": r.uniform(0.1, 0.3), "open_bb": r.choice([2.0, 2.5, 3.0, 4.0]),
                "bet_pct": r.uniform(0.55, 0.85), "call_pct": r.uniform(0.35, 0.7),
                "raise_pct": r.uniform(0.85, 0.97), "bet": r.choice([0.5, 0.66, 1.0]), "bluff": r.uniform(0, 0.12)}

    def play(self, t, me, opps):
        p = self.p
        s = self.strength(me, t)
        to_call = max(t.current_bet - me.bet, 0)
        bb = t.big_blind
        if t.phase == "PREFLOP":
            top = 1.0 - s
            raised = t.current_bet > bb
            if not raised:
                if top <= p["open_top"]:
                    return self.finish(t, me, "raise", int(p["open_bb"] * bb) + bb * sum(o.bet >= bb for o in opps))
                return self.finish(t, me, "check" if to_call == 0 else ("call" if top <= p["open_top"] * 1.3 else "fold"))
            if top <= p["threebet_top"]:
                return self.finish(t, me, "raise", 3 * t.current_bet)
            if top <= p["call_top"] and to_call <= 0.35 * (me.stack + me.bet):
                return self.finish(t, me, "call")
            return self.finish(t, me, "fold")
        if to_call == 0:
            if s >= p["bet_pct"] or self.rng.random() < p["bluff"]:
                return self.finish(t, me, "raise", max(t.minimum_raise, int(p["bet"] * t.pot)))
            return self.finish(t, me, "check")
        if s >= p["raise_pct"]:
            return self.finish(t, me, "raise", t.current_bet * 3)
        price = to_call / (t.pot + to_call)
        return self.finish(t, me, "call" if s >= p["call_pct"] + 0.5 * price else "fold")


class ShoveBot(GenBot):
    family = "gen_shove"

    def draw(self, r):
        return {"shove_top": r.uniform(0.05, 0.25), "call_top": r.uniform(0.03, 0.15), "post_pct": r.uniform(0.8, 0.95)}

    def play(self, t, me, opps):
        p = self.p
        s = self.strength(me, t)
        to_call = max(t.current_bet - me.bet, 0)
        if t.phase == "PREFLOP":
            top = 1.0 - s
            short = (me.stack + me.bet) <= 15 * t.big_blind
            limit = p["shove_top"] * (2.0 if short else 1.0)
            if t.current_bet <= t.big_blind and top <= limit:
                return self.finish(t, me, "raise", me.bet + me.stack)
            if t.current_bet > t.big_blind and top <= p["call_top"]:
                return self.finish(t, me, "raise", me.bet + me.stack)
            return self.finish(t, me, "fold")
        if s >= p["post_pct"]:
            return self.finish(t, me, "raise", me.bet + me.stack)
        return self.finish(t, me, "check" if to_call == 0 else "fold")


class LagBot(GenBot):
    family = "gen_lag"

    def draw(self, r):
        return {"open_top": r.uniform(0.35, 0.7), "threebet_top": r.uniform(0.1, 0.25), "cbet": r.uniform(0.6, 0.95),
                "barrel": r.uniform(0.3, 0.7), "call_pct": r.uniform(0.3, 0.55), "size": r.choice([0.66, 1.0, 1.5])}

    def play(self, t, me, opps):
        p = self.p
        s = self.strength(me, t)
        to_call = max(t.current_bet - me.bet, 0)
        if t.phase == "PREFLOP":
            top = 1.0 - s
            if top <= p["threebet_top"] or (t.current_bet <= t.big_blind and top <= p["open_top"]):
                return self.finish(t, me, "raise", max(3 * t.current_bet, 3 * t.big_blind))
            if top <= p["open_top"] and to_call <= 0.2 * (me.stack + me.bet):
                return self.finish(t, me, "call")
            return self.finish(t, me, "check" if to_call == 0 else "fold")
        if to_call == 0:
            freq = p["cbet"] if t.phase == "FLOP" else p["barrel"]
            if s > 0.7 or self.rng.random() < freq:
                return self.finish(t, me, "raise", max(t.minimum_raise, int(p["size"] * t.pot)))
            return self.finish(t, me, "check")
        if s > 0.9:
            return self.finish(t, me, "raise", t.current_bet * 3)
        price = to_call / (t.pot + to_call)
        return self.finish(t, me, "call" if s > p["call_pct"] + 0.4 * price else "fold")


class PassiveBot(GenBot):
    family = "gen_passive"

    def draw(self, r):
        return {"play_top": r.uniform(0.4, 0.9), "call_pct": r.uniform(0.15, 0.45), "raise_pct": r.uniform(0.92, 0.99)}

    def play(self, t, me, opps):
        p = self.p
        s = self.strength(me, t)
        to_call = max(t.current_bet - me.bet, 0)
        if t.phase == "PREFLOP":
            if 1.0 - s <= 0.04:
                return self.finish(t, me, "raise", 3 * t.current_bet)
            if 1.0 - s <= p["play_top"] and to_call <= 0.3 * (me.stack + me.bet):
                return self.finish(t, me, "call")
            return self.finish(t, me, "check" if to_call == 0 else "fold")
        if s >= p["raise_pct"]:
            return self.finish(t, me, "raise", t.current_bet + max(t.minimum_raise, int(0.5 * t.pot)))
        if to_call == 0:
            return self.finish(t, me, "check")
        return self.finish(t, me, "call" if s >= p["call_pct"] else "fold")


class Eq1Bot(EqBot):
    family = "gen_eq1"

    def draw(self, r):
        d = super().draw(r)
        d["vs_one"] = True
        d["open_eq"] = r.uniform(0.55, 0.7)
        d["fold_margin"] = r.uniform(-0.05, 0.02)
        return d


class TiltBot(EqBot):
    family = "gen_tilt"

    def draw(self, r):
        d = super().draw(r)
        d["noise"] = r.uniform(0.05, 0.2)
        d["tilt_drop"] = r.uniform(0.15, 0.35)
        return d

    def play(self, t, me, opps):
        total = me.stack + me.contribution
        start = t.starting_stack
        tilted = total < (1 - self.p["tilt_drop"]) * start
        if tilted:
            p = dict(self.p)
            p.update(open_eq=self.p["open_eq"] - 0.15, raise_eq=self.p["raise_eq"] - 0.15,
                     fold_margin=self.p["fold_margin"] - 0.1, allin_eq=self.p["allin_eq"] - 0.15)
            saved, self.p = self.p, p
            try:
                return super().play(t, me, opps)
            finally:
                self.p = saved
        return super().play(t, me, opps)


FAMILIES = {cls.family: cls for cls in (EqBot, ChartBot, ShoveBot, LagBot, PassiveBot, Eq1Bot, TiltBot)}
TRAIN_FAMILIES = ("gen_eq", "gen_chart", "gen_shove")
TEST_FAMILIES = ("gen_lag", "gen_passive", "gen_eq1", "gen_tilt")
