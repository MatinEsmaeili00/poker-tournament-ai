"""
Tournament utility: value a decision by P(finish the match with the most chips).

Model ("Gaussian race"): after H more hands, player i's chips are approximately
    final_i = s_i + mu_i * H + sigma * sqrt(H) * Z_i,   Z_i independent N(0, 1),
and a busted player (s_i = 0) is out. Then
    W(s, H) = P(final_me > final_j for every live opponent j)
            = E_z[ prod_j Phi((s_me + mu_me H + v z - s_j - mu_j H) / v) ],  v = sigma sqrt(H)
computed with Gauss-Hermite quadrature. sigma (and the drifts) are fit by maximum
likelihood on simulated match trajectories (train/fit_utility.py), not guessed.

Use in a decision: decision.evaluate() gives, per candidate action and Monte Carlo sample,
our chip result and which opponent wins the rest of the pot. Each sample becomes a stack
vector after this hand; the action value is the mean of W over samples. Early in a match W
is close to linear in chips (same choices as chip EV); late in a match, or for very big
pots, it becomes risk-averse when leading and risk-seeking when behind.
"""

import math

import numpy as np

NODES, WEIGHTS = np.polynomial.hermite_e.hermegauss(24)
WEIGHTS = WEIGHTS / math.sqrt(2 * math.pi)


def norm_cdf(x):
    """Standard normal CDF, vectorized (Abramowitz-Stegun 7.1.26 erf, |error| < 1.5e-7)."""
    z = np.abs(x) / math.sqrt(2.0)
    t = 1.0 / (1.0 + 0.3275911 * z)
    poly = t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429))))
    erf = 1.0 - poly * np.exp(-z * z)
    return 0.5 * (1.0 + np.sign(x) * erf)


def win_probability(stacks, hands_left, sigma=150.0, mu_me=0.0, mu_opp=0.0):
    """
    stacks: array (m, P), column 0 = us, others = every other seated player (0 = busted).
    mu_opp: scalar, or array (P-1,) with one drift (chips/hand) per opponent column.
    Returns P(we finish with the most chips) for each of the m rows.
    """
    stacks = np.asarray(stacks, dtype=np.float64)
    h = max(float(hands_left), 0.0)
    v = sigma * math.sqrt(h) + 1e-3
    me = stacks[:, :1] + mu_me * h                     # (m, 1)
    opp = stacks[:, 1:]
    alive = opp > 0
    opp_mean = opp + np.asarray(mu_opp, dtype=np.float64) * h
    # (m, nodes, opps)
    z = (me[:, :, None] + v * NODES[None, :, None] - opp_mean[:, None, :]) / v
    p = np.where(alive[:, None, :], norm_cdf(z), 1.0).prod(axis=2)
    w = p @ WEIGHTS
    return np.where(stacks[:, 0] > 0, w, 0.0)


class TournamentUtility:
    def __init__(self, sigma=150.0, mu_me=0.0, mu_opp=0.0, min_hands=0.0, opp_drift_weight=0.0,
                 drift_shrink=30.0):
        self.sigma = sigma
        self.mu_me = mu_me
        self.mu_opp = mu_opp
        self.min_hands = min_hands
        self.opp_drift_weight = opp_drift_weight   # 0 = ignore observed opponent results
        self.drift_shrink = drift_shrink           # pseudo-hands of zero drift (shrinkage)

    def opponent_drifts(self, table, seats):
        """Observed chips/hand of each opponent this match (public: profit_loss, hands_played),
        shrunk toward 0. A bot that bleeds chips is expected to keep bleeding."""
        if not self.opp_drift_weight:
            return self.mu_opp
        out = []
        for pid in seats[1:]:
            s = table.seats[pid]
            hands = getattr(s, "hands_played", 0) or 0
            rate = s.profit_loss / (hands + self.drift_shrink)
            out.append(self.mu_opp + self.opp_drift_weight * max(-40.0, min(40.0, rate)))
        return np.array(out)

    def hands_left_after(self, table):
        return max(table.max_hands - table.hand_number, self.min_hands)

    def stack_vectors(self, table, me_id, opps, out):
        """Per action: (n, P) arrays of every seated player's chips after this hand."""
        seats = [me_id] + [pid for pid in table.order if pid != me_id]
        base = np.array([table.seats[pid].stack for pid in seats], dtype=np.float64)
        col = {pid: j for j, pid in enumerate(seats)}
        vectors = []
        for (action, amount), my_delta, (opp_pay, winner_idx, rest) in zip(out.actions, out.samples, out.flows):
            n = len(my_delta)
            v = np.broadcast_to(base, (n, len(base))).copy()
            v[:, 0] += my_delta
            for i, o in enumerate(opps):
                j = col[o.pid]
                if opp_pay is not None:
                    v[:, j] -= opp_pay[:, i]
                v[:, j] += np.where(winner_idx == i, rest, 0.0)
            # chips are conserved: what we and the winner take never exceeds the pot
            vectors.append(np.maximum(v, 0.0))
        return vectors

    def choose(self, table, me_id, opps, out):
        h = self.hands_left_after(table)
        seats = [me_id] + [pid for pid in table.order if pid != me_id]
        mu_opp = self.opponent_drifts(table, seats)
        base = np.array([[table.seats[pid].stack for pid in seats]], dtype=np.float64)
        # the raise margin is in chips: convert with the local slope dW/dchips
        up = base.copy()
        up[0, 0] += table.big_blind * 5
        w0, w1 = win_probability(np.vstack([base, up]), h, self.sigma, self.mu_me, mu_opp)
        scale = max((w1 - w0) / (table.big_blind * 5), 1e-9)
        best_i, best_v = 0, -np.inf
        for i, vec in enumerate(self.stack_vectors(table, me_id, opps, out)):
            # outcomes take few distinct values: evaluate W once per distinct stack vector
            uniq, inverse = np.unique(np.round(vec), axis=0, return_inverse=True)
            w = win_probability(uniq, h, self.sigma, self.mu_me, mu_opp)
            value = float(w[inverse.ravel()].mean())
            value -= out.margins[i] * scale
            if value > best_v:
                best_i, best_v = i, value
        return out.actions[best_i], best_v
