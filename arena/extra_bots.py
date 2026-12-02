"""New bots for the arena: Apex variants (for A/B tests) and generated opponents."""

from dataclasses import replace

from apex.bot import ApexBot, Config
from apex.decision import Params

from .botapi import ArenaBot


class ApexArena(ArenaBot):
    wants_broadcasts = True

    def __init__(self, player_id, seed=None, config=None, strategy="apex"):
        super().__init__(player_id, seed)
        self.strategy = strategy
        self.bot = ApexBot(player_id, config=config, seed=seed)

    def observe(self, payload):
        self.bot.observe(payload)

    def decide(self, payload):
        return self.bot.decide(payload)

    @property
    def internal_errors(self):
        return self.bot.internal_errors


_PRIORS = {}


def load_priors(path="models/priors.json"):
    if path not in _PRIORS:
        import json
        from pathlib import Path
        full = Path(__file__).resolve().parent.parent / path
        _PRIORS[path] = json.loads(full.read_text())
    return _PRIORS[path]


def apex_variant(name, priors_path=None, **overrides):
    def factory(player_id, seed=None):
        cfg = replace(Config(), **overrides)
        if priors_path:
            cfg = replace(cfg, priors=load_priors(priors_path))
        return ApexArena(player_id, seed, config=cfg, strategy=name)
    return factory


from .genbots import FAMILIES  # noqa: E402

EXTRA = {
    **FAMILIES,
    "apex": apex_variant("apex"),
    "apex_port": apex_variant("apex_port", samples=400, use_eta=False, learn_showdowns=False),
    "apex_noeta": apex_variant("apex_noeta", use_eta=False),
    "apex_400": apex_variant("apex_400", samples=400),
    "apex_8000": apex_variant("apex_8000", samples=8000),
    "apex_tourn": apex_variant("apex_tourn", tournament=True),
    "apex_sized": apex_variant("apex_sized", params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_sized_tourn": apex_variant("apex_sized_tourn", tournament=True,
                                     params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_sized_priors": apex_variant("apex_sized_priors", priors_path="models/priors.json",
                                      params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_abs": apex_variant("apex_abs", pf_absolute=True,
                             params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_abs_noeta": apex_variant("apex_abs_noeta", pf_absolute=True, use_eta=False,
                                   params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_abs_w": apex_variant("apex_abs_w", pf_absolute=True, adaptive_width=True,
                               params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_abs_w_noeta": apex_variant("apex_abs_w_noeta", pf_absolute=True, adaptive_width=True, use_eta=False,
                                     params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_fix": apex_variant("apex_fix", pf_absolute=True, adaptive_width=True, use_eta=False,
                             params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_fix_mu40": apex_variant("apex_fix_mu40", pf_absolute=True, adaptive_width=True, use_eta=False,
                                  tournament=True, mu_me=40.0, opp_drift_weight=0.5,
                                  params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_abs_mu40": apex_variant("apex_abs_mu40", pf_absolute=True, tournament=True, mu_me=40.0,
                                  opp_drift_weight=0.5, params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_sized_pf": apex_variant("apex_sized_pf", pushfold=True,
                                  params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_st_mu20": apex_variant("apex_st_mu20", tournament=True, mu_me=20.0, opp_drift_weight=0.5,
                                 params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_st_mu40": apex_variant("apex_st_mu40", tournament=True, mu_me=40.0, opp_drift_weight=0.5,
                                 params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
}
