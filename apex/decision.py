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


@dataclass
class Params:
    realization: dict = None
    in_position_bonus: float = IN_POSITION_BONUS
    raise_fractions: tuple = RAISE_FRACTIONS
    raise_margin: float = RAISE_MARGIN

    def __post_init__(self):
        if self.realization is None:
            self.realization = dict(REALIZATION)


def raise_targets(current_bet, minimum_raise, my_bet, my_stack, pot, fractions):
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
        targets.add(int(min(max(round(t), low), high)))
    targets.add(high)
    return sorted(targets)


class Outcomes:
    """Per-action arrays of per-sample chip results (relative to folding now)."""

    def __init__(self):
        self.actions = []       # (action, amount)
        self.samples = []       # np.ndarray per action
        self.margins = []       # EV handicap per action (chips)

    def add(self, action, amount, values, margin=0.0):
        self.actions.append((action, amount))
        self.samples.append(values)
        self.margins.append(margin)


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
    ties_all = (opp_scores == best_all[:, None]).sum(axis=1)
    share_all = np.where(my_scores > best_all, 1.0, np.where(my_scores == best_all, 1.0 / (ties_all + 1), 0.0))

    out = Outcomes()
    if to_call == 0:
        out.add("check", 0, realization * share_all * pot)
    else:
        add = min(to_call, me.stack)
        effective_pot = pot - sum(max(0, o.bet - my_cap) for o in opps)
        r = 1.0 if (add == me.stack or nobody_can_act) else realization
        out.add("fold", 0, np.zeros(n))
        out.add("call", 0, r * share_all * (effective_pot + add) - add)

    if can_raise:
        margin = params.raise_margin * max(pot, table.big_blind)
        preflop = street == "PREFLOP"
        for target in raise_targets(table.current_bet, table.minimum_raise, me.bet, me.stack, pot,
                                    params.raise_fractions):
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
                    situation = "pf_raised" if preflop else "post"
                    th[i] = 1.0 - o.model.continue_probability(situation, price)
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
            called = r * share * (pot + eff_add + extra) - eff_add
            out.add("raise", target, np.where(anyone, called, float(pot)), margin)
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
