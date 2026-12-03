"""
Expected-value action choice over simulated showdowns (RangeEV's method, vectorized).

For every candidate action we compute, per Monte Carlo sample s, the chips we end up with
relative to folding now (chips already in the pot are sunk):

    fold        0
    check       R * share_s * pot
    call        r * share_s * (pot + add) - add
    raise to T  if every opponent folds in sample s:  + pot
                otherwise:  R * share_s(callers) * (pot + our_add + callers_adds) - our_add

Who calls in sample s: opponent i continues iff his sampled hand's percentile inside his
range u_s,i >= 1 - c_i(price_i), where c_i is his learned continue probability for that
price (strongest part of the range continues). R is a realization discount for streets
still to come (1.0 on the river or when all-in).

Returning per-sample outcomes (not only the mean) lets the tournament layer replace "mean
chips" by "mean utility of the resulting stack" (apex/tournament.py).
"""

from dataclasses import dataclass

import numpy as np

REALIZATION = {"PREFLOP": 0.90, "FLOP": 0.93, "TURN": 0.96, "RIVER": 1.0}
IN_POSITION_BONUS = 0.03
RAISE_FRACTIONS = (0.5, 0.75, 1.0, 1.5, 2.5)
RAISE_MARGIN = 0.02


@dataclass
class Opp:
    pid: str
    bet: int
    stack: int
    can_act: bool
    u: np.ndarray          # percentile of every combo inside this opponent's range
    model: object
    reraised: bool = False # already bet/raised this street: responds as "re-raised" (E8)


@dataclass
class Params:
    realization: dict = None
    in_position_bonus: float = IN_POSITION_BONUS
    raise_fractions: tuple = RAISE_FRACTIONS
    raise_margin: float = RAISE_MARGIN
    # All-in restrictions (None = always consider all-in, RangeEV's behaviour):
    preflop_allin_max_bb: float | None = None   # shove preflop only if effective stack <= this many bb
    allin_spr_max: float | None = None          # postflop all-in only if stack <= this * pot
    preflop_fractions: tuple | None = None      # raise sizes preflop (default: raise_fractions)
    # E17 bluff experiment: scales every opponent's learned P(continue) when we consider a raise.
    # < 1 = assume they fold more (more bluffs), > 1 = assume they call more (fewer bluffs).
    continue_scale: float = 1.0

    def __post_init__(self):
        if self.realization is None:
            self.realization = dict(REALIZATION)


def raise_targets(current_bet, minimum_raise, my_bet, my_stack, pot, fractions, allow_allin=True):
    high = my_bet + my_stack
    if high <= current_bet:
        return []
    low = current_bet + minimum_raise
    if high < low:
        return [high]
    to_call = current_bet - my_bet
    targets = set()
    for f in fractions:
        t = f * pot if current_bet == 0 else current_bet + f * (pot + to_call)
        t = int(min(max(round(t), low), high))
        if t >= 0.6 * high:          # a raise this big commits us: make it the all-in
            t = high
        targets.add(t)
    if allow_allin:
        targets.add(high)
    elif high in targets and len(targets) > 1:
        targets.discard(high)
    return sorted(targets)


class Outcomes:
    """Per-action arrays of per-sample chip results (relative to folding now)."""

    def __init__(self):
        self.actions = []       # (action, amount)
        self.samples = []       # np.ndarray per action: our chips vs folding now
        self.margins = []       # EV handicap per action (chips)
        self.flows = []         # (opp_pay (n,k) | None, winner (n,) opp index or -1, rest (n,) chips)

    def add(self, action, amount, values, margin=0.0, flow=None):
        self.actions.append((action, amount))
        self.samples.append(values)
        self.margins.append(margin)
        self.flows.append(flow)


def evaluate(table, me, opps, my_scores, opp_scores, opp_combos, in_position, can_raise, params):
    """Build the Outcomes for every legal candidate action."""
    street = table.phase
    pot = table.pot
    to_call = max(table.current_bet - me.bet, 0)
    my_cap = me.bet + me.stack
    realization = params.realization[street]
    if in_position and street != "RIVER":
        realization += params.in_position_bonus
    nobody_can_act = not any(o.can_act for o in opps)
    n, k = opp_scores.shape
    my_scores = my_scores.astype(np.int64)
    opp_scores = opp_scores.astype(np.int64)

    us = np.empty((n, k), dtype=np.float32)
    for i, o in enumerate(opps):
        us[:, i] = o.u[opp_combos[:, i]]

    best_all = opp_scores.max(axis=1)
    winner_all = opp_scores.argmax(axis=1)
    ties_all = (opp_scores == best_all[:, None]).sum(axis=1)
    share_all = np.where(my_scores > best_all, 1.0, np.where(my_scores == best_all, 1.0 / (ties_all + 1), 0.0))

    out = Outcomes()
    if to_call == 0:
        take = realization * share_all * pot
        out.add("check", 0, take, flow=(None, winner_all, pot - take))
    else:
        add = min(to_call, me.stack)
        effective_pot = pot - sum(max(0, o.bet - my_cap) for o in opps)
        r = 1.0 if (add == me.stack or nobody_can_act) else realization
        out.add("fold", 0, np.zeros(n), flow=(None, winner_all, np.full(n, float(pot))))
        take = r * share_all * (effective_pot + add)
        out.add("call", 0, take - add, flow=(None, winner_all, effective_pot + add - take))

    if can_raise:
        margin = params.raise_margin * max(pot, table.big_blind)
        preflop = street == "PREFLOP"
        allow_allin = True
        biggest_opp = max((o.bet + o.stack for o in opps), default=0)
        effective = min(my_cap, biggest_opp)
        if preflop and params.preflop_allin_max_bb is not None:
            allow_allin = (effective <= params.preflop_allin_max_bb * table.big_blind
                           or to_call >= my_cap / 3)
        if not preflop and params.allin_spr_max is not None:
            allow_allin = me.stack <= params.allin_spr_max * pot or to_call >= my_cap / 3
        fractions = params.preflop_fractions if (preflop and params.preflop_fractions) else params.raise_fractions
        for target in raise_targets(table.current_bet, table.minimum_raise, me.bet, me.stack, pot,
                                    fractions, allow_allin):
            my_add = target - me.bet
            pot_after = pot + my_add
            th = np.empty(k, dtype=np.float32)
            adds = np.zeros(k)
            caps = np.zeros(k)
            everyone_all_in = True
            for i, o in enumerate(opps):
                if o.can_act and o.bet < target:
                    call_amount = min(target - o.bet, o.stack)
                    price = call_amount / (pot_after + call_amount)
                    if o.reraised:
                        situation = "pf_reraised" if preflop else "post_reraised"
                    else:
                        situation = "pf_raised" if preflop else "post"
                    th[i] = 1.0 - min(o.model.continue_probability(situation, price) * params.continue_scale, 1.0)
                    adds[i] = call_amount
                    caps[i] = o.bet + call_amount
                    if o.stack > target - o.bet:
                        everyone_all_in = False
                else:
                    th[i] = -1.0
                    caps[i] = o.bet
            r = 1.0 if (target == my_cap or everyone_all_in) else realization
            cont = us >= th[None, :]
            anyone = cont.any(axis=1)
            extra = cont @ adds
            cap = np.where(cont, caps[None, :], 0.0).max(axis=1)
            eff_add = np.where(cap >= target, target, np.maximum(cap, me.bet)) - me.bet
            masked = np.where(cont, opp_scores, -1).max(axis=1)
            ties = (cont & (opp_scores == masked[:, None])).sum(axis=1)
            share = np.where(my_scores > masked, 1.0, np.where(my_scores == masked, 1.0 / (ties + 1), 0.0))
            final_pot = pot + eff_add + extra
            take = r * share * final_pot
            called = take - eff_add
            winner = np.where(cont, opp_scores, -1).argmax(axis=1)
            flow = (cont * adds[None, :], np.where(anyone, winner, -1), np.where(anyone, final_pot - take, 0.0))
            out.add("raise", target, np.where(anyone, called, float(pot)), margin, flow)
    out.equity = float(share_all.mean())
    return out


def choose_by_mean(out):
    """Highest mean chips; a raise must beat every passive option by its margin."""
    best_i, best_v = None, -np.inf
    for i, ((action, _), values, margin) in enumerate(zip(out.actions, out.samples, out.margins)):
        v = float(values.mean()) - margin
        if v > best_v:
            best_i, best_v = i, v
    return out.actions[best_i], best_v
