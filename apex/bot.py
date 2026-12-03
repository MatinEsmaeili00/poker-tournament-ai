"""
ApexBot: Bayesian ranges + simulated-showdown EV on the Rust core, tournament aware.

    bot = ApexBot(player_id)
    bot.observe(payload)                 # every state message
    action, amount = bot.decide(payload) # when current_turn == player_id

Every action leaving `decide` passes `make_legal`, which enforces the server's rules
(raise target bounds, short all-in reopen rule, no raise vs only all-in players, call/check
consistency). Any exception inside the decision returns the server-safe fallback
(check if free, else fold).
"""

import random
import time
from dataclasses import dataclass, field

import numpy as np

import apex_core

from .cards import PREFLOP_PERCENTILE, combo_class, live_mask
from .decision import Opp, Params, choose_by_mean, evaluate
from .state import read_table
from .tracker import Tracker, percentiles


@dataclass
class Config:
    samples: int = 2000              # Monte Carlo showdowns per decision
    threads: int = 1
    use_eta: bool = False            # mix learned noise into ranges (E7: hurts vs tight players)
    learn_showdowns: bool = True
    adaptive: bool = True
    narrow: bool = True
    tournament: bool = False         # utility of final stacks instead of chip EV (apex/tournament.py)
    sigma: float = 200.0             # utility volatility, fit by train/fit_utility.py (E4)
    mu_me: float = 0.0               # our expected chips/hand (skill drift) in the utility
    opp_drift_weight: float = 0.0    # weight of opponents' observed chips/hand in the utility
    utility_last_hands: int = 1000   # use the utility only when this many hands (or fewer) remain
    params: Params = field(default_factory=lambda: Params(preflop_allin_max_bb=25, allin_spr_max=1.5))  # E4
    priors: dict | None = None
    budget_s: float = 2.0            # soft deadline for one decision
    pf_absolute: bool = True         # preflop: frequencies act on absolute hand strength (E7)
    adaptive_width: bool = True      # range cut softness scales with the kept fraction (E7)
    reraise_situations: bool = True  # separate continue model for players who already bet this street (E8)
    pushfold: bool = False           # heads-up short-stack push/fold equilibrium (models/pushfold.json)
    pushfold_max_bb: float = 12.0
    # E15: table-adaptive risk attitude. mu_me becomes a function of the table read (opponent
    # models, apex/adaptive.py) and, if results_hands > 0, of our own results against these
    # opponents (current match + earlier matches): mu = (results_hands * mu_table + profit) /
    # (results_hands + hands).
    adaptive_mu: bool = False
    mu_model: dict | None = None     # {"intercept": a, "coef": {feature: b}}
    mu_bounds: tuple = (10.0, 150.0)
    results_hands: float = 0.0
    # E17: bluff detector (learned per-opponent action noise, apex/opponents.py) and a separate
    # risk floor once only one opponent is left in the match.
    learn_noise: bool = False
    noise_prior: dict | None = None  # {"post_raise": [mean, strength], ...}; default (0.10, 4) each
    mu_floor_hu: float | None = None
    noise_map: dict | None = None    # {"pf_raise": spec, "post_raise": spec, "call": c}, spec: apex.opponents.map_noise
    noise_strength: float = 8.0      # map + learn_noise: weight of the map's value vs showdowns


_PUSHFOLD = {}


def _load_pushfold(path="models/pushfold.json"):
    if path not in _PUSHFOLD:
        import json
        from pathlib import Path
        full = Path(__file__).resolve().parent.parent / path
        _PUSHFOLD[path] = json.loads(full.read_text()) if full.exists() else None
    return _PUSHFOLD[path]


def safe_action(table, me_id):
    me = table.seats.get(me_id)
    if me is not None and me.bet == table.current_bet:
        return "check", 0
    return "fold", 0


class ApexBot:
    def __init__(self, player_id, config=None, seed=None, models=None):
        self.player_id = player_id
        self.cfg = config or Config()
        self.rng = random.Random(seed)
        self.models = models if models is not None else {}
        self.tracker = Tracker(player_id, self.models, adaptive=self.cfg.adaptive, narrow=self.cfg.narrow,
                               learn_showdowns=self.cfg.learn_showdowns, priors=self.cfg.priors,
                               pf_absolute=self.cfg.pf_absolute, adaptive_width=self.cfg.adaptive_width,
                               learn_noise=self.cfg.learn_noise, noise_prior=self.cfg.noise_prior,
                               noise_map=self.cfg.noise_map, noise_strength=self.cfg.noise_strength)
        self.last_info = {}
        self.internal_errors = 0        # exceptions caught inside decide (fallback used)
        from .adaptive import ResultsMemory
        self.results = ResultsMemory()
        self.utility = None
        if self.cfg.tournament:
            from .tournament import TournamentUtility
            self.utility = TournamentUtility(sigma=self.cfg.sigma, mu_me=self.cfg.mu_me,
                                             opp_drift_weight=self.cfg.opp_drift_weight)

    # ------------------------------------------------------------------ API
    def observe(self, payload):
        table = read_table(payload)
        self.tracker.observe(table)
        self.last_table = table
        if table.hand_number > 0 and self.player_id in table.seats:
            self.results.observe(table, self.player_id, self.tracker.match_id)
        return table

    def table_mu(self, table):
        """The risk attitude for this table (E15); the fixed mu_me unless adaptive_mu."""
        if not self.cfg.adaptive_mu or not self.cfg.mu_model:
            return self.cfg.mu_me
        from .adaptive import feature_mu, table_features
        features = table_features(self.tracker, table, self.player_id)
        mu = self.cfg.mu_me if features is None else feature_mu(features, self.cfg.mu_model)
        if self.cfg.results_hands > 0:
            profit, hands = self.results.totals(table, self.player_id)
            mu = (self.cfg.results_hands * mu + profit) / (self.cfg.results_hands + hands)
        lo, hi = self.cfg.mu_bounds
        if self.cfg.mu_floor_hu is not None and features is not None and features.get("n_opp") == 1:
            lo = self.cfg.mu_floor_hu
        return min(max(mu, lo), hi)

    def report(self):
        """End-of-match summary for experiments: the table read and our result."""
        from .adaptive import table_features
        table = getattr(self, "last_table", None)
        if table is None or self.player_id not in table.seats:
            return {}
        me = table.seats[self.player_id]
        out = {"mu_used": self.utility.mu_me if self.utility is not None else None,
               "profit": me.profit_loss, "hands": me.hands_played}
        if self.cfg.adaptive_mu:
            out["mu_end"] = round(self.table_mu(table), 2)
        pids = [pid for pid in table.order if pid != self.player_id]
        if pids:
            from .adaptive import FEATURES, opponent_features
            rows = [opponent_features(self.tracker.model(pid)) for pid in pids]
            out["features_all"] = {k: round(sum(r[k] for r in rows) / len(rows), 4) for k in FEATURES}
        return out

    def decide(self, payload):
        """observe + choose + commit (what the arena and simple callers use)."""
        table = self.observe(payload)
        action, amount = self.choose(table)
        self.commit(table, action, amount)
        return action, amount

    def choose(self, table):
        """Pick a legal action for the observed table. Does not change tracker state."""
        start = time.perf_counter()
        try:
            action, amount = self._decide(table)
        except Exception as error:          # never crash at the table
            self.internal_errors += 1
            self.last_info = {"error": repr(error)}
            action, amount = safe_action(table, self.player_id)
        action, amount = self.make_legal(table, action, amount)
        self.last_info["ms"] = (time.perf_counter() - start) * 1000
        return action, amount

    def commit(self, table, action, amount):
        """Record the action actually sent (short all-in rule, pending responses)."""
        self.tracker.after_our_action(table, action, amount)

    # ------------------------------------------------------------- legality
    def may_raise(self, table):
        me = table.seats[self.player_id]
        if me.stack <= 0 or me.all_in or me.bet + me.stack <= table.current_bet:
            return False
        if not any(s.can_act for pid, s in table.seats.items() if pid != self.player_id):
            return False
        hand = self.tracker.hand
        acted = hand.acted_level.get(table.phase) if hand else None
        if acted is not None and acted > 0 and table.current_bet - acted < table.minimum_raise:
            return False
        return True

    def make_legal(self, table, action, amount):
        me = table.seats.get(self.player_id)
        if me is None:
            return "fold", 0
        to_call = max(table.current_bet - me.bet, 0)
        if action in ("raise", "bet"):
            if not self.may_raise(table):
                action = "call" if to_call > 0 else "check"
            else:
                high = me.bet + me.stack
                low = table.current_bet + table.minimum_raise
                target = high if high < low else max(low, min(int(amount), high))
                if target <= table.current_bet:
                    action = "call" if to_call > 0 else "check"
                else:
                    return "raise", int(target)
        if action == "call" and to_call == 0:
            return "check", 0
        if action == "check" and to_call > 0:
            return "fold", 0
        if action == "fold" and to_call == 0:
            return "check", 0
        if action not in ("check", "call", "fold"):
            return safe_action(table, self.player_id)
        return action, 0

    # ------------------------------------------------------------- decision
    def _opponents(self, table):
        me = table.seats[self.player_id]
        hand = self.tracker.hand
        dead = list(me.hole) + list(table.board)
        live = live_mask(dead)
        opps, weights = [], []
        for pid in table.order:
            seat = table.seats[pid]
            if pid == self.player_id or not seat.dealt or seat.folded:
                continue
            w = hand.ranges.get(pid) if hand else None
            w = live.astype(np.float32) if w is None else w * live
            model = self.tracker.model(pid)
            if self.cfg.use_eta and w.sum() > 0:
                eta = model.eta
                w = (1 - eta) * w / w.sum() + eta * live / live.sum()
            w = w.astype(np.float32)
            reraised = self.cfg.reraise_situations and hand is not None and \
                pid in hand.street_raisers.get(table.phase, ())
            if self.cfg.pf_absolute and table.phase == "PREFLOP" and not reraised:
                u = PREFLOP_PERCENTILE          # continue thresholds on absolute strength
            else:
                u = percentiles(w, table.board)
            opps.append(Opp(pid, seat.bet, seat.stack, seat.can_act, u, model, reraised))
            weights.append(w)
        return opps, (np.stack(weights) if weights else None)

    def _in_position(self, table):
        live = [pid for pid in table.order if table.seats[pid].dealt and not table.seats[pid].folded]
        if table.dealer in table.order:
            d = table.order.index(table.dealer)
            rotated = table.order[d + 1:] + table.order[:d + 1]
            live = [pid for pid in rotated if pid in live]
        return bool(live) and live[-1] == self.player_id

    def _pushfold(self, table, me):
        """Heads-up push/fold equilibrium (CFR+, train/pushfold_cfr.py) when both are short."""
        dealt = [pid for pid in table.order if table.seats[pid].dealt]
        if table.phase != "PREFLOP" or len(dealt) != 2:
            return None
        opp = table.seats[dealt[0] if dealt[1] == self.player_id else dealt[1]]
        effective = min(me.stack + me.bet, opp.stack + opp.bet)
        depth = int(round(effective / table.big_blind))
        if depth > self.cfg.pushfold_max_bb or depth < 2:
            return None
        table_pf = _load_pushfold()
        if table_pf is None:
            return None
        entry = table_pf["depths"].get(str(min(max(depth, 2), 25)))
        cls = combo_class(*me.hole)
        if table.current_bet <= table.big_blind and me.bet < table.big_blind and table.dealer == self.player_id:
            shove = self.rng.random() < entry["shove"][cls]          # small blind, first to act
            return ("raise", me.bet + me.stack) if shove else ("fold", 0)
        if opp.all_in or opp.bet >= effective:                       # facing a shove
            return ("call", 0) if self.rng.random() < entry["call"][cls] else ("fold", 0)
        return None

    def _decide(self, table):
        me = table.seats[self.player_id]
        if table.current_turn != self.player_id or not me.hole:
            return safe_action(table, self.player_id)
        if self.cfg.pushfold:
            choice = self._pushfold(table, me)
            if choice is not None:
                self.last_info = {"pushfold": True}
                return choice
        opps, weights = self._opponents(table)
        if not opps:
            return safe_action(table, self.player_id)
        seed = self.rng.getrandbits(63)
        my, opp, combos = apex_core.simulate(list(me.hole), list(table.board), weights, self.cfg.samples, seed,
                                             self.cfg.threads)
        out = evaluate(table, me, opps, my, opp, combos, self._in_position(table), self.may_raise(table),
                       self.cfg.params)
        hands_left = table.max_hands - table.hand_number
        if self.utility is not None and hands_left <= self.cfg.utility_last_hands:
            self.utility.mu_me = self.table_mu(table)
            (action, amount), value = self.utility.choose(table, self.player_id, opps, out)
        else:
            (action, amount), value = choose_by_mean(out)
        self.last_info = {"eq": out.equity, "value": value, "n_opp": len(opps)}
        return action, amount
