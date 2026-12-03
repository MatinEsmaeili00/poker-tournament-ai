"""
Reconstruct every opponent action from consecutive state messages and update
(1) the long-term opponent model and (2) the opponent's hand range for this hand.

Port of RangeEV's tracker (poker-range-ev-bot/rangeev/tracker.py, which handles both
full broadcasts and on-turn-only views) with:
  * ranges as numpy float32[1326] and Rust percentiles (apex_core.range_percentiles);
  * showdown reveals feeding the opponent's noise posterior (OpponentModel.record_showdown);
  * a `voluntary` set per hand (who put chips in by choice), used by the showdown update.

Why diff-based and not `last_action`: the server's `last_action` is overwritten by
`payout` when an action ends the hand (the final fold or call is never reported), so
chip/bet/fold differences are the only complete source.
"""

import numpy as np

import apex_core

from .cards import COMBO_INDEX, PREFLOP_PERCENTILE, PREFLOP_STRENGTH, live_mask
from .opponents import OpponentModel
from .state import BOARD_SIZE, STREETS

RAISE_NOISE = 0.10
CALL_NOISE = 0.15
CALL_CAP = 0.35
CHECK_CAP = 0.50
SIGMOID_WIDTH = 0.06

_strength_cache = {}


def strength_for(board):
    key = tuple(board)
    s = _strength_cache.get(key)
    if s is None:
        s = PREFLOP_STRENGTH if not board else apex_core.board_strength(list(board))
        if len(_strength_cache) > 256:
            _strength_cache.clear()
        _strength_cache[key] = s
    return s


def percentiles(weights, board):
    return apex_core.range_percentiles(weights, strength_for(board))


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def keep_top(weights, u, fraction, noise, width=SIGMOID_WIDTH):
    fraction = min(max(fraction, 0.01), 1.0)
    if fraction >= 0.999:
        return
    cut = 1.0 - fraction
    weights *= (noise * fraction + (1.0 - noise) * _sigmoid((u - cut) / width)).astype(np.float32)


def cap_top(weights, u, fraction, strength, width=SIGMOID_WIDTH):
    if fraction <= 0.0 or strength <= 0.0:
        return
    cut = 1.0 - min(fraction, 1.0)
    weights *= (1.0 - strength * _sigmoid((u - cut) / width)).astype(np.float32)


class SeatMemo:
    __slots__ = ("bet", "folded", "all_in", "contribution", "profit_loss", "dealt", "connected")

    def __init__(self, bet, folded, all_in, contribution, profit_loss, dealt, connected=True):
        self.bet, self.folded, self.all_in = bet, folded, all_in
        self.contribution, self.profit_loss = contribution, profit_loss
        self.dealt, self.connected = dealt, connected

    @classmethod
    def from_seat(cls, s):
        return cls(s.bet, s.folded, s.all_in, s.contribution, s.profit_loss, s.dealt, s.connected)

    def same_as(self, s):
        return self.bet == s.bet and self.folded == s.folded and self.all_in == s.all_in


class HandState:
    def __init__(self, key, table, me):
        self.key = key
        self.me = me
        self.order = list(table.order)
        self.dealer = table.dealer
        self.big_blind = table.big_blind
        self.seats = {}
        self.phase = None
        self.turn = None
        self.level = 0
        self.pot = 0
        self.board = []
        self.ranges = {}
        self.pending = {}
        self.acted_level = {}
        self.voluntary = set()
        self.aggressor = {}          # street -> last player who bet/raised
        self.street_raisers = {}     # street -> players who bet/raised on it (E8: re-raised spots)
        self.raises = {}             # street -> number of bets/raises
        self.closed = False
        self.log = []
        self.noise_events = {}       # pid -> [(class, f, width, u)] for the showdown check (E17)

    def rotation(self, start, stop):
        if start not in self.order:
            return []
        n = len(self.order)
        i = self.order.index(start)
        out = []
        for offset in range(n):
            pid = self.order[(i + offset) % n]
            if offset > 0 and pid == stop:
                break
            out.append(pid)
        return out

    def first_actor_after(self, pid, predicate):
        if pid not in self.order:
            return None
        n = len(self.order)
        i = self.order.index(pid)
        for offset in range(1, n + 1):
            candidate = self.order[(i + offset) % n]
            if predicate(candidate):
                return candidate
        return None


class Tracker:
    def __init__(self, me, models, adaptive=True, narrow=True, learn_showdowns=True, priors=None,
                 pf_absolute=False, sigmoid_width=SIGMOID_WIDTH, adaptive_width=False,
                 learn_noise=False, noise_prior=None, noise_map=None, noise_strength=8.0):
        self.me = me
        # E17 frequency map: an action a player takes often says little about his cards.
        # noise = clip(a + b * f) per group {"pf_raise": [a, b], "post_raise": [a, b], "call": c}
        self.noise_map = noise_map
        # with both: the map's value is the prior mean (worth noise_strength observations) and
        # showdowns correct it ("he showed a bluff after betting")
        self.noise_strength = noise_strength
        # E17 bluff detector: per-opponent action noise learned from showdowns (opponents.py)
        self.learn_noise = learn_noise
        self.noise_prior = noise_prior
        self.sigmoid_width = sigmoid_width
        # adaptive_width: the soft cut is at most a third of the kept fraction, so a 5% range
        # is not blurred to 15% (E7).
        self.adaptive_width = adaptive_width
        # Preflop frequencies are measured mostly from first actions (full ranges), so they
        # describe ABSOLUTE strength: "raises with the top f of all hands". Applying them
        # relative to an already-narrowed range double-narrows (E7: the nit leak).
        self.pf_absolute = pf_absolute
        self.models = models
        self.adaptive = adaptive
        self.narrow = narrow
        self.learn_showdowns = learn_showdowns
        self.priors = priors
        self.match_id = 0
        self.last_hand_number = None
        self.last_hands_completed = None
        self.hand = None
        self.last_signature = None
        self.new_match_flag = False

    def model(self, pid):
        m = self.models.get(pid)
        if m is None:
            m = OpponentModel(pid, adaptive=self.adaptive, priors=self.priors, noise_prior=self.noise_prior)
            self.models[pid] = m
        return m

    @staticmethod
    def signature(t):
        return (t.hand_number, t.hands_completed, t.phase, t.current_turn, t.current_bet,
                tuple((s.pid, s.bet, s.folded, s.all_in, s.stack, s.hole is not None) for s in t.seats.values()))

    def observe(self, table):
        sig = self.signature(table)
        if sig == self.last_signature:
            return
        self.last_signature = sig
        new_match = (self.last_hand_number is not None and
                     (table.hand_number < self.last_hand_number or table.hands_completed < self.last_hands_completed))
        if new_match:
            self.match_id += 1
            self.new_match_flag = True
        self.last_hand_number = table.hand_number
        self.last_hands_completed = table.hands_completed
        key = (self.match_id, table.hand_number)
        betting = table.phase in STREETS

        if self.hand is not None and self.hand.key != key:
            self._close_hand(self.hand, table, terminal=False, same_match=not new_match)
            self.hand = None
        if self.hand is None:
            if betting and table.hand_number > 0:
                self.hand = self._open_hand(key, table)
            return
        if self.hand.closed:
            return
        if betting:
            self._diff(self.hand, table)
        else:
            if table.phase == "SHOWDOWN":
                self._learn_showdown(self.hand, table)
            self._close_hand(self.hand, table, terminal=True, same_match=True)

    def after_our_action(self, table, action, amount):
        hand = self.hand
        if hand is None:
            return
        me = table.seats[self.me]
        level = amount if action == "raise" else table.current_bet
        hand.acted_level[table.phase] = level
        if action == "fold":
            return
        added = (amount - me.bet) if action == "raise" else min(max(table.current_bet - me.bet, 0), me.stack)
        pot_after = table.pot + max(added, 0)
        preflop = table.phase == "PREFLOP"
        for pid, seat in table.seats.items():
            if pid == self.me or not seat.can_act or seat.bet >= level:
                continue
            to_call = min(level - seat.bet, seat.stack)
            price = to_call / (pot_after + to_call)
            if pid in hand.street_raisers.get(table.phase, ()):
                situation = "pf_reraised" if preflop else "post_reraised"
            else:
                situation = ("pf_open" if level <= table.big_blind else "pf_raised") if preflop else "post"
            hand.pending[pid] = (situation, price, seat.contribution, seat.profit_loss)
        if action == "raise":
            hand.street_raisers.setdefault(table.phase, set()).add(self.me)

    # ------------------------------------------------------------------ lifecycle
    def _open_hand(self, key, table):
        hand = HandState(key, table, self.me)
        me = table.seats.get(self.me)
        dead = me.hole if me is not None and me.hole else []
        live = live_mask(dead).astype(np.float32)
        for pid, seat in table.seats.items():
            if pid != self.me and seat.dealt:
                hand.ranges[pid] = live.copy()
                self.model(pid).hands += 1
        if table.phase != "PREFLOP":
            self._sync(hand, table)
            return hand
        sb, bb = table.small_blind_player, table.big_blind_player
        for pid, seat in table.seats.items():
            start_stack = table.starting_stack + seat.profit_loss
            bet = 0
            if seat.dealt and pid == sb:
                bet = min(table.small_blind, start_stack)
            if seat.dealt and pid == bb:
                bet = min(table.big_blind, start_stack)
            hand.seats[pid] = SeatMemo(bet, not seat.dealt, seat.dealt and bet > 0 and bet == start_stack,
                                       bet, seat.profit_loss, seat.dealt, seat.connected)
        hand.phase = "PREFLOP"
        hand.level = table.big_blind
        hand.pot = sum(m.bet for m in hand.seats.values())
        hand.board = []
        hand.turn = hand.first_actor_after(
            bb, lambda pid: hand.seats[pid].dealt and not hand.seats[pid].folded
            and not hand.seats[pid].all_in and hand.seats[pid].connected)
        self._diff(hand, table)
        return hand

    def _sync(self, hand, table):
        for pid, seat in table.seats.items():
            hand.seats[pid] = SeatMemo.from_seat(seat)
        hand.phase = table.phase
        hand.turn = table.current_turn
        hand.level = table.current_bet
        hand.pot = table.pot
        hand.board = list(table.board)

    def _close_hand(self, hand, table, terminal, same_match):
        if hand.closed:
            return
        hand.closed = True
        for pid, (situation, price, contribution, profit_loss) in hand.pending.items():
            seat = table.seats.get(pid)
            if seat is None:
                continue
            if terminal:
                folded = seat.folded
            elif same_match:
                folded = seat.profit_loss - profit_loss == -contribution
            else:
                continue
            self.model(pid).record_response(situation, price, not folded)
            hand.log.append((hand.phase, pid, "fold" if folded else "continue", price))
        hand.pending.clear()

    def _learn_showdown(self, hand, table):
        if not self.learn_showdowns:
            return
        me = table.seats.get(self.me)
        dead = list(table.board) + (me.hole if me is not None and me.hole else [])
        live = live_mask(dead)
        for pid, seat in table.seats.items():
            if pid == self.me or seat.hole is None or pid not in hand.voluntary:
                continue
            weights = hand.ranges.get(pid)
            if weights is None:
                continue
            a, b = sorted(seat.hole)
            combo = COMBO_INDEX[(a, b)]
            if not live[combo]:
                continue
            self.model(pid).record_showdown(combo, weights, live)
        if self.learn_noise:
            for pid, seat in table.seats.items():
                events = hand.noise_events.get(pid)
                if pid == self.me or seat.hole is None or not events:
                    continue
                a, b = sorted(seat.hole)
                combo = COMBO_INDEX[(a, b)]
                model = self.model(pid)
                for cls, f, w, u in events:
                    s = float(_sigmoid((u[combo] - (1.0 - f)) / w))
                    model.record_noise(cls, f, s)

    # ------------------------------------------------------------------ replay
    def _diff(self, hand, table):
        if table.phase == hand.phase:
            changed = any(not hand.seats[pid].same_as(seat) for pid, seat in table.seats.items() if pid in hand.seats)
            if not changed and table.current_turn == hand.turn:
                return
            actors = hand.rotation(hand.turn, table.current_turn)
            self._replay(hand, table, actors, table.phase, hand.level, hand.pot)
        elif table.phase in STREETS and hand.phase in STREETS:
            passed = STREETS.index(table.phase) - STREETS.index(hand.phase)
            if passed <= 0:
                self._sync(hand, table)
                return
            tail_folded = self._replay_tail(hand, table, passed)
            if passed == 1:
                start_pot = table.pot - sum(seat.bet for seat in table.seats.values())
                for pid, seat in table.seats.items():
                    if pid not in hand.seats:
                        continue
                    memo = hand.seats[pid]
                    memo.bet = 0
                    memo.folded = memo.folded or pid in tail_folded
                    memo.all_in = seat.all_in and seat.bet == 0
                    memo.contribution = seat.contribution - seat.bet

                def can_start(pid):
                    m = hand.seats.get(pid)
                    return m is not None and m.dealt and not m.folded and not m.all_in and m.connected

                first = hand.first_actor_after(hand.dealer, can_start)
                actors = hand.rotation(first, table.current_turn) if first else []
                self._replay(hand, table, actors, table.phase, 0, start_pot)
        self._sync(hand, table)

    def _replay(self, hand, table, actors, street, level, pot):
        board = table.board[:BOARD_SIZE[street]]
        for pid in actors:
            memo = hand.seats.get(pid)
            seat = table.seats.get(pid)
            if memo is None or seat is None or not memo.dealt or memo.folded or memo.all_in:
                continue
            before, after = memo.bet, seat.bet
            facing = level - before
            price = facing / (pot + facing) if facing > 0 else 0.0
            if seat.folded:
                action = "fold"
            elif after > level:
                action = "raise"
            elif after > before:
                action = "call"
            elif facing <= 0:
                action = "check"
            else:
                continue
            if pid != self.me:
                self._record(hand, pid, street, action, facing, price, level, board)
            if action == "raise":
                level = after
                hand.aggressor[street] = pid
                hand.street_raisers.setdefault(street, set()).add(pid)
                hand.raises[street] = hand.raises.get(street, 0) + 1
            if after > before:
                pot += after - before

    def _replay_tail(self, hand, table, passed):
        tail_folded = set()
        board = table.board[:BOARD_SIZE[hand.phase]]
        level, pot = hand.level, hand.pot
        for pid in hand.rotation(hand.turn, hand.turn):
            memo = hand.seats.get(pid)
            seat = table.seats.get(pid)
            if memo is None or seat is None or not memo.dealt or memo.folded or memo.all_in:
                continue
            added = seat.contribution - memo.contribution
            if passed == 1:
                added -= seat.bet
            facing = level - memo.bet
            price = facing / (pot + facing) if facing > 0 else 0.0
            if seat.folded and added <= 0:
                if facing > 0:
                    tail_folded.add(pid)
                    if pid != self.me:
                        self._record(hand, pid, hand.phase, "fold", facing, price, level, board)
                continue
            if added <= 0:
                continue
            final_bet = memo.bet + added
            action = "raise" if (passed == 1 and final_bet > level) else "call"
            if pid != self.me:
                self._record(hand, pid, hand.phase, action, facing, price, level, board)
            if action == "raise":
                level = final_bet
                hand.aggressor[hand.phase] = pid
                hand.street_raisers.setdefault(hand.phase, set()).add(pid)
                hand.raises[hand.phase] = hand.raises.get(hand.phase, 0) + 1
            pot += added
        return tail_folded

    def _record(self, hand, pid, street, action, facing, price, level_before, board):
        model = self.model(pid)
        hand.pending.pop(pid, None)
        hand.log.append((street, pid, action, round(price, 3)))
        reraised = pid in hand.street_raisers.get(street, ())
        if street == "PREFLOP":
            situation = "pf_reraised" if reraised else ("pf_open" if level_before <= hand.big_blind else "pf_raised")
            response = situation
            if action in ("call", "raise"):
                model.vpip.add(True)
                model.pfr.add(action == "raise")
            elif action == "fold" and pid not in hand.voluntary:
                model.vpip.add(False)
                model.pfr.add(False)
        else:
            situation = "post_reraised" if (reraised and facing > 0) else ("post_facing" if facing > 0 else "post_open")
            response = "post_reraised" if (reraised and facing > 0) else "post"
        if action in ("call", "raise"):
            hand.voluntary.add(pid)
        if facing > 0:
            model.record_response(response, price, action != "fold")
        model.record_aggression(situation, action == "raise")
        if action == "fold" or not self.narrow:
            return
        weights = hand.ranges.get(pid)
        if weights is None:
            return
        # First responses preflop: frequencies measured over full ranges -> absolute strength.
        # Re-raised spots: measured over the player's own betting range -> relative.
        absolute = self.pf_absolute and street == "PREFLOP" and not reraised
        u = PREFLOP_PERCENTILE if absolute else percentiles(weights, board)
        aggression = model.aggression_frequency(situation)

        def width(f):
            return min(self.sigmoid_width, max(0.008, f / 3)) if self.adaptive_width else self.sigmoid_width

        group = "pf" if street == "PREFLOP" else "post"
        if self.noise_map:
            from .opponents import map_noise
            raise_noise = map_noise(self.noise_map[group + "_raise"], aggression, model.vpip.mean)
            call_noise = self.noise_map.get("call", CALL_NOISE)
            if self.learn_noise:
                from .opponents import beta_grid_prior
                raise_noise = model.noise(group + "_raise", beta_grid_prior(raise_noise, self.noise_strength))
                call_noise = model.noise(group + "_call", beta_grid_prior(call_noise, self.noise_strength))
        elif self.learn_noise:
            raise_noise, call_noise = model.noise(group + "_raise"), model.noise(group + "_call")
        else:
            raise_noise, call_noise = RAISE_NOISE, CALL_NOISE
        # caps say "he would have raised with his best hands": only as true as his raises are
        adjusted = self.learn_noise or self.noise_map
        cap_scale = max(1.0 - raise_noise, 0.0) / (1.0 - RAISE_NOISE) if adjusted else 1.0
        if action == "raise":
            keep_top(weights, u, aggression, raise_noise, width(aggression))
            if self.learn_noise and aggression < 0.999:
                hand.noise_events.setdefault(pid, []).append((group + "_raise", min(max(aggression, 0.01), 1.0),
                                                              width(aggression), u))
        elif action == "call":
            cont = model.continue_probability(response, price)
            keep_top(weights, u, cont, call_noise, width(cont))
            cap_top(weights, u, aggression, min(CALL_CAP * cap_scale, 1.0), width(aggression))
            if self.learn_noise and cont < 0.999:
                hand.noise_events.setdefault(pid, []).append((group + "_call", min(max(cont, 0.01), 1.0),
                                                              width(cont), u))
        elif action == "check":
            cap_top(weights, u, aggression, min(CHECK_CAP * cap_scale, 1.0), width(aggression))
