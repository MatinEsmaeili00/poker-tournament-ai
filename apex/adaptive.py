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


def feature_mu(features, mu_model):
    """Risk attitude from the table read: intercept + sum(coef * feature), clipped."""
    mu = mu_model.get("intercept", 0.0)
    for k, c in mu_model.get("coef", {}).items():
        mu += c * features.get(k, 0.0)
    return mu


class ResultsMemory:
    """
    Our own results against a set of opponents, across matches ("learning from wins and losses").

    Keyed by the set of opponent ids at the table; holds the chips we won or lost and the hands we
    played in finished matches against that set. Together with the current match (profit_loss and
    hands_played are public in every state) it gives a realized chips/hand estimate that
    adaptive_mu blends with the table-read estimate:
        mu = (k * mu_table + profit) / (k + hands)
    """

    def __init__(self, data=None):
        self.data = {k: list(v) for k, v in (data or {}).items()}   # key -> [profit, hands]
        self.current_key = None
        self.current = (0, 0)
        self.match_id = None

    @staticmethod
    def key_of(table, me):
        return ",".join(sorted(pid for pid in table.order if pid != me))

    def observe(self, table, me, match_id):
        seat = table.seats.get(me)
        if seat is None:
            return
        if self.match_id is not None and match_id != self.match_id:
            self.close_match()
        self.match_id = match_id
        if self.current_key is None or table.hand_number <= 1:
            self.current_key = self.key_of(table, me)
        self.current = (seat.profit_loss, seat.hands_played)

    def close_match(self):
        profit, hands = self.current
        if self.current_key is not None and hands > 0:
            entry = self.data.setdefault(self.current_key, [0, 0])
            entry[0] += profit
            entry[1] += hands
        self.current_key, self.current = None, (0, 0)

    def totals(self, table, me):
        key = self.current_key or self.key_of(table, me)
        profit, hands = self.data.get(key, (0, 0))
        return profit + self.current[0], hands + self.current[1]

    def to_dict(self):
        return {k: v for k, v in self.data.items()}
