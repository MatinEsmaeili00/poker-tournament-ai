"""Name -> bot factory for every strategy the arena can seat."""

_REGISTRY = {}


def register(name, factory):
    _REGISTRY[name] = factory


def _load():
    if _REGISTRY:
        return
    from .legacy_bots import LEGACY
    _REGISTRY.update(LEGACY)
    try:
        from . import extra_bots  # generated opponents + the new bot (added later)
        _REGISTRY.update(extra_bots.EXTRA)
    except ImportError as error:
        if "extra_bots" not in str(error):
            raise
    from .challenger import factories          # the CSC 4444 challenger, if a checkout exists
    _REGISTRY.update(factories())


def names():
    _load()
    return sorted(_REGISTRY)


def make_bot(name, player_id, seed=None):
    _load()
    if name.startswith("apex_final:"):
        # the final configuration with Config overrides, e.g. apex_final:{"mu_me":80}
        import json
        from dataclasses import replace
        from apex.final import load_final_config
        from .extra_bots import ApexArena
        overrides = json.loads(name[len("apex_final:"):])
        priors_path = overrides.pop("priors_path", None)
        if priors_path:
            from .extra_bots import load_priors
            overrides["priors"] = load_priors(priors_path)
        mu_path = overrides.pop("mu_model_path", None)
        scale = overrides.pop("mu_scale", 1.0)
        if mu_path:                       # E15: fitted table-read model, optionally rescaled
            model = json.loads(open(mu_path).read())
            overrides["mu_model"] = {"intercept": model["intercept"] * scale,
                                     "coef": {k: v * scale for k, v in model["coef"].items()}}
        base = load_final_config(overrides.pop("config_path", None))
        params = overrides.pop("params", None)        # decision Params overrides, e.g. {"raise_margin": 0}
        if params:
            overrides["params"] = replace(base.params, **params)
        cfg = replace(base, **overrides)
        return ApexArena(player_id, seed, config=cfg, strategy=name)
    if name.startswith("apex:"):
        from apex.tunable import from_name
        from .extra_bots import ApexArena
        return ApexArena(player_id, seed, config=from_name(name), strategy="apex*")
    if name not in _REGISTRY:
        raise ValueError(f"unknown bot '{name}'. Known: {', '.join(sorted(_REGISTRY))}")
    return _REGISTRY[name](player_id, seed=seed)
