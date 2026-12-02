"""
Table reading for the adaptive risk attitude (E14/E15).

Every opponent's Bayesian model (apex/opponents.py) is summarized into a few numbers that
describe its style; the table is the average over the opponents still in the match:

  vpip      share of hands it put chips in voluntarily preflop
  pfr       share of hands it raised preflop
  c_post    P(continue | facing a postflop bet at pot odds 0.33)   high = calling station
  c_pf      P(continue | facing a preflop raise at pot odds 0.33)
  a_post    P(bet | checked to it postflop)                        high = aggressive
  a_pf      P(raise | unopened pot preflop)

These are posterior means, so early in a match they sit at the population prior and move
as the opponent acts; with persisted models they start the next match already informed.
"""

FEATURES = ("vpip", "pfr", "c_post", "c_pf", "a_post", "a_pf")


def opponent_features(model):
    return {
        "vpip": model.vpip.mean,
        "pfr": model.pfr.mean,
        "c_post": model.continue_probability("post", 0.33),
        "c_pf": model.continue_probability("pf_raised", 0.33),
        "a_post": model.aggression_frequency("post_open"),
        "a_pf": model.aggression_frequency("pf_open"),
    }


def table_opponents(table, me):
    """Opponents still in the match (chips behind or in this hand)."""
    return [pid for pid in table.order if pid != me and table.seats[pid].total > 0]


def table_features(tracker, table, me):
    pids = table_opponents(table, me)
    if not pids:
        return None
    rows = [opponent_features(tracker.model(pid)) for pid in pids]
    out = {k: sum(r[k] for r in rows) / len(rows) for k in FEATURES}
    out["n_opp"] = len(pids)
    return out
