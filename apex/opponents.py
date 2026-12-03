"""
Bayesian opponent model (from RangeEV, extended).

Kept from RangeEV (poker-range-ev-bot/rangeev/opponents.py):
  * Aggression frequencies with Beta priors in 4 situations
        pf_open, pf_raised, post_open, post_facing
  * P(continue | price) by Bayesian logistic regression (MAP alpha, fixed slope) in 3
    situations: pf_open, pf_raised, post. price = to_call / (pot + to_call).

New:
  * Noise posterior from showdowns. Range narrowing assumes "a player who takes an action
    with frequency f does it with the strongest f of his range". Bots that bluff a lot or
    play randomly break that. Model: with probability eta the action was independent of
    strength. At each showdown, the revealed hand of a player who put money in voluntarily
    has likelihood   P(hand | eta) = eta * uniform(hand) + (1 - eta) * range(hand).
    We keep a posterior over a grid of eta values; its mean sets how much of the uniform
    distribution is mixed back into that opponent's range.
  * Simple descriptive stats (VPIP, PFR, hands seen) for logs, and to/from dict so models
    persist across matches and can be initialised from recorded data.
  * E17 bluff detector: a learned "noise" per opponent and action class (pf_raise, pf_call,
    post_raise, post_call). The tracker narrows a range on an action with
        P(action | hand at percentile u) = noise * f + (1 - noise) * [u in the top f]
    (f = the action's learned frequency). The old tracker used a fixed noise (0.10 for bets).
    Each showdown checks the hands a player bet or called with against the range we held at
    that moment: L(noise) = noise * f + (1 - noise) * sigmoid((u - (1 - f)) / width).
    Bettors whose bets are independent of their cards (fold-equity bots) get noise -> 1, so
    their bets stop narrowing the range; value bettors keep noise near 0.
"""

import math

import numpy as np

SLOPE = 5.0
PRICE_CENTER = 0.33
ALPHA_PRIOR_SD = 1.5
MAX_OBSERVATIONS = 600

AGGRESSION_PRIORS = {
    "pf_open": (0.12, 8.0),
    "pf_raised": (0.08, 8.0),
    "post_open": (0.35, 8.0),
    "post_facing": (0.10, 8.0),
    # facing a raise after having bet/raised on this street (re-raise = 4-bet / re-raise);
    # fitted on 1,000 recorded matches (E8, models/priors_e8.json)
    "pf_reraised": (0.57, 3.0),
    "post_reraised": (0.78, 7.0),
}
CONTINUE_PRIORS = {
    "pf_open": (0.40, 0.30),
    "pf_raised": (0.38, 0.35),
    "post": (0.30, 0.55),
    # a player who already bet/raised this street almost always continues when raised:
    # fitted on 1,000 recorded matches (E8): 0.94 preflop, 0.99 postflop at price 0.33
    "pf_reraised": (0.33, 0.94),
    "post_reraised": (0.33, 0.98),
}

NOISE_CLASSES = ("pf_raise", "pf_call", "post_raise", "post_call")
NOISE_GRID = np.array([0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.65, 0.8, 0.95], dtype=np.float64)


def beta_grid_prior(mean, strength):
    """Discretized Beta(mean * strength, (1 - mean) * strength) over NOISE_GRID, as log weights."""
    a, b = max(mean * strength, 1e-3), max((1 - mean) * strength, 1e-3)
    logw = (a - 1) * np.log(NOISE_GRID) + (b - 1) * np.log(1 - NOISE_GRID)
    return logw - logw.max()


def map_noise(spec, f, vpip):
    """E17 bluff read: how independent of his cards a raise is (0 = only strong hands, 1 = any hand).

    spec [a, b]: clip(a + b * f), f = how often he makes this raise (tuned by CMA-ES, E17).
    spec {"intercept", "f", "vpip", "f_vpip"}: sigmoid of a linear score in f and his VPIP, fitted by
    maximum likelihood on where real hands sat in our ranges (train/fit_bluff_read.py, E17d). VPIP
    separates a tight player who bets often after the flop (strong hands: a nit) from a loose one
    (a fold-equity bettor)."""
    if isinstance(spec, dict):
        z = (spec.get("intercept", 0.0) + spec.get("f", 0.0) * f + spec.get("vpip", 0.0) * vpip
             + spec.get("f_vpip", 0.0) * f * vpip)
        value = _sigmoid(z)
    else:
        a, b = spec
        value = a + b * f
    return min(max(value, 0.02), 0.95)


ETA_GRID = np.array([0.02, 0.08, 0.15, 0.25, 0.4, 0.6, 0.85], dtype=np.float64)
ETA_PRIOR = np.array([0.12, 0.22, 0.22, 0.18, 0.12, 0.08, 0.06], dtype=np.float64)


def _logit(p):
    return math.log(p / (1.0 - p))


def _sigmoid(x):
    if x < -30:
        return 0.0
    if x > 30:
        return 1.0
    return 1.0 / (1.0 + math.exp(-x))


class BetaFrequency:
    def __init__(self, prior_mean, strength):
        self.prior_mean = prior_mean
        self.strength = strength
        self.hits = 0
        self.trials = 0

    def add(self, hit):
        self.trials += 1
        self.hits += 1 if hit else 0

    @property
    def mean(self):
        return (self.hits + self.strength * self.prior_mean) / (self.trials + self.strength)


class ContinueModel:
    """P(continue | price) = sigmoid(alpha - SLOPE * (price - PRICE_CENTER)), alpha by MAP."""

    def __init__(self, reference_price, reference_continue):
        self.alpha_prior = _logit(reference_continue) + SLOPE * (reference_price - PRICE_CENTER)
        self.alpha = self.alpha_prior
        self.observations = []
        self._dirty = False

    def add(self, price, continued):
        self.observations.append((min(max(price, 0.0), 0.6), 1.0 if continued else 0.0))
        if len(self.observations) > MAX_OBSERVATIONS:
            del self.observations[: len(self.observations) - MAX_OBSERVATIONS]
        self._dirty = True

    def _fit(self):
        alpha = self.alpha
        inv_var = 1.0 / ALPHA_PRIOR_SD ** 2
        offsets = np.array([SLOPE * (p - PRICE_CENTER) for p, _ in self.observations])
        ys = np.array([y for _, y in self.observations])
        for _ in range(25):
            p = 1.0 / (1.0 + np.exp(-(alpha - offsets))) if len(ys) else np.zeros(0)
            gradient = -(alpha - self.alpha_prior) * inv_var + float(np.sum(ys - p))
            curvature = -inv_var - float(np.sum(p * (1 - p)))
            step = gradient / curvature
            alpha -= max(-2.0, min(2.0, step))
            if abs(step) < 1e-6:
                break
        self.alpha = alpha
        self._dirty = False

    def probability(self, price):
        if self._dirty:
            self._fit()
        return _sigmoid(self.alpha - SLOPE * (price - PRICE_CENTER))

    @property
    def count(self):
        return len(self.observations)


class OpponentModel:
    def __init__(self, player_id, adaptive=True, priors=None, noise_prior=None):
        self.player_id = player_id
        self.adaptive = adaptive
        agg = dict(AGGRESSION_PRIORS)
        cont = dict(CONTINUE_PRIORS)
        if priors:
            agg.update({k: tuple(v[:2]) for k, v in priors.get("aggression", {}).items()})
            cont.update({k: tuple(v[:2]) for k, v in priors.get("continue", {}).items()})
        self.aggression = {k: BetaFrequency(*v) for k, v in agg.items()}
        self.continuing = {k: ContinueModel(*v) for k, v in cont.items()}
        eta_prior = np.array(priors["eta_prior"]) if priors and priors.get("eta_prior") else ETA_PRIOR
        self.eta_log_post = np.log(np.maximum(eta_prior, 1e-9))
        self.showdowns = 0
        self.vpip = BetaFrequency(0.3, 2.0)
        self.pfr = BetaFrequency(0.12, 2.0)
        self.hands = 0
        # E17: {class: (mean, strength)} -> log posterior over NOISE_GRID per action class
        noise_prior = noise_prior or {}
        self.noise_prior = {c: beta_grid_prior(*noise_prior.get(c, (0.10, 4.0))) for c in NOISE_CLASSES}
        self.noise_loglik = {c: np.zeros(len(NOISE_GRID)) for c in NOISE_CLASSES}   # showdown evidence
        self.noise_obs = {c: 0 for c in NOISE_CLASSES}

    # ---- learning
    def record_aggression(self, situation, raised):
        if self.adaptive:
            self.aggression[situation].add(raised)

    def record_response(self, situation, price, continued):
        if self.adaptive:
            self.continuing[situation].add(price, continued)

    def record_showdown(self, combo, weights, live):
        """Revealed `combo` vs the range we held (weights over live combos)."""
        if not self.adaptive:
            return
        total = float(weights[live].sum())
        n_live = int(live.sum())
        if total <= 0 or n_live == 0:
            return
        p_range = float(weights[combo]) / total
        p_uniform = 1.0 / n_live
        like = ETA_GRID * p_uniform + (1 - ETA_GRID) * p_range
        self.eta_log_post += np.log(np.maximum(like, 1e-300))
        self.eta_log_post -= self.eta_log_post.max()
        self.showdowns += 1

    def record_noise(self, cls, f, s):
        """A revealed hand after an action of class `cls`: kept share f, s = sigmoid cut value of the hand."""
        if not self.adaptive or cls not in self.noise_loglik:
            return
        like = NOISE_GRID * f + (1 - NOISE_GRID) * s
        ll = self.noise_loglik[cls] + np.log(np.maximum(like, 1e-12))
        self.noise_loglik[cls] = ll - ll.max()
        self.noise_obs[cls] += 1

    # ---- queries
    def noise(self, cls, prior=None):
        """Posterior mean of the action noise: showdown evidence x prior (log weights over NOISE_GRID;
        default the fixed noise_prior; the tracker passes one centred on the frequency map)."""
        log_post = (self.noise_prior[cls] if prior is None else prior) + self.noise_loglik[cls]
        post = np.exp(log_post - log_post.max())
        return float(np.dot(post, NOISE_GRID) / post.sum())

    def aggression_frequency(self, situation):
        return self.aggression[situation].mean

    def continue_probability(self, situation, price):
        return self.continuing[situation].probability(price)

    @property
    def eta(self):
        post = np.exp(self.eta_log_post)
        return float(np.dot(post, ETA_GRID) / post.sum())

    def summary(self):
        parts = [f"{k}={v.mean:.2f}({v.trials})" for k, v in self.aggression.items()]
        parts += [f"cont_{k}@.33={m.probability(0.33):.2f}({m.count})" for k, m in self.continuing.items()]
        parts.append(f"eta={self.eta:.2f}({self.showdowns})")
        parts += [f"noise_{c}={self.noise(c):.2f}({self.noise_obs[c]})" for c in NOISE_CLASSES]
        return f"{self.player_id}: " + " ".join(parts)

    # ---- persistence
    def to_dict(self):
        return {
            "player_id": self.player_id,
            "aggression": {k: [v.prior_mean, v.strength, v.hits, v.trials] for k, v in self.aggression.items()},
            "continue": {k: [m.alpha_prior, m.observations[-MAX_OBSERVATIONS:]] for k, m in self.continuing.items()},
            "eta_log_post": self.eta_log_post.tolist(),
            "showdowns": self.showdowns,
            "vpip": [self.vpip.hits, self.vpip.trials],
            "pfr": [self.pfr.hits, self.pfr.trials],
            "hands": self.hands,
            "noise": {c: [self.noise_loglik[c].tolist(), self.noise_obs[c]] for c in NOISE_CLASSES},
        }

    @classmethod
    def from_dict(cls, d, adaptive=True):
        m = cls(d["player_id"], adaptive=adaptive)
        for k, (prior, strength, hits, trials) in d["aggression"].items():
            if k not in m.aggression:
                continue
            f = m.aggression[k]
            f.prior_mean, f.strength, f.hits, f.trials = prior, strength, hits, trials
        for k, (alpha_prior, obs) in d["continue"].items():
            if k not in m.continuing:
                continue
            c = m.continuing[k]
            c.alpha_prior = alpha_prior
            c.alpha = alpha_prior
            c.observations = [tuple(o) for o in obs]
            c._dirty = bool(obs)
        m.eta_log_post = np.array(d["eta_log_post"])
        m.showdowns = d["showdowns"]
        for name in ("vpip", "pfr"):           # absent in files written before E15
            if name in d:
                getattr(m, name).hits, getattr(m, name).trials = d[name]
        m.hands = d.get("hands", 0)
        for c, (loglik, n) in d.get("noise", {}).items():   # absent before E17
            if c in m.noise_loglik and len(loglik) == len(NOISE_GRID):
                m.noise_loglik[c] = np.array(loglik, dtype=np.float64)
                m.noise_obs[c] = n
        return m
