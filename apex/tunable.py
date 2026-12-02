"""
The Apex parameters that training may change, with bounds, and how to build a Config.

A parameter vector is written as a bot name "apex:{json}" so any candidate can be seated in
the arena (arena/registry.py parses it). Defaults reproduce the hand-set values.
"""

import json
from dataclasses import replace

from .bot import Config
from .decision import Params

# name: (low, high, default)
SPACE = {
    "r_pre": (0.65, 1.0, 0.90),         # realization factors (share of equity realized)
    "r_flop": (0.70, 1.0, 0.93),
    "r_turn": (0.75, 1.0, 0.96),
    "ip_bonus": (0.0, 0.12, 0.03),
    "raise_margin": (0.0, 0.10, 0.02),  # raise must beat passive options by this share of pot
    "pre_allin_bb": (8.0, 60.0, 25.0),  # consider preflop shoves only at or below this depth
    "allin_spr": (0.5, 5.0, 1.5),       # consider postflop all-in only if stack <= this * pot
    "sigma": (80.0, 400.0, 200.0),      # tournament utility volatility (if tournament=True)
    "mu_me": (0.0, 120.0, 40.0),        # our skill drift in the utility (chips/hand); E4b: higher = better so far
    "opp_drift": (0.0, 1.5, 0.5),       # weight of opponents' observed chips/hand
}


def defaults():
    return {k: v[2] for k, v in SPACE.items()}


def clip(params):
    return {k: min(max(float(params.get(k, SPACE[k][2])), SPACE[k][0]), SPACE[k][1]) for k in SPACE}


def config_from(params, base=None, **extra):
    p = clip(params)
    base = base or Config()
    realization = {"PREFLOP": p["r_pre"], "FLOP": p["r_flop"], "TURN": p["r_turn"], "RIVER": 1.0}
    dp = replace(base.params, realization=realization, in_position_bonus=p["ip_bonus"],
                 raise_margin=p["raise_margin"], preflop_allin_max_bb=p["pre_allin_bb"],
                 allin_spr_max=p["allin_spr"])
    return replace(base, params=dp, sigma=p["sigma"], mu_me=p["mu_me"], opp_drift_weight=p["opp_drift"], **extra)


def bot_name(params, **flags):
    return "apex:" + json.dumps({"p": clip(params), **flags}, separators=(",", ":"))


def from_name(name):
    spec = json.loads(name[len("apex:"):])
    flags = {k: v for k, v in spec.items() if k != "p"}
    priors = None
    if flags.pop("priors", None):
        priors = json.loads(open(flags.pop("priors_path", "models/priors.json")).read())
    return config_from(spec.get("p", {}), priors=priors, **flags)
