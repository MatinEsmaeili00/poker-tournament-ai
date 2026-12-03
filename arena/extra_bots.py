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

    def report(self):
        return self.bot.report()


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

# Historical variants pin every setting they were measured with (defaults have changed since).
_V0 = dict(use_eta=True, pf_absolute=False, adaptive_width=False, reraise_situations=False, params=Params())

def _final(player_id, seed=None):
    from apex.final import load_final_config
    return ApexArena(player_id, seed, config=load_final_config(), strategy="apex_final")


def _from_file(path, name, **overrides):
    def factory(player_id, seed=None):
        from apex.final import load_final_config
        cfg = replace(load_final_config(path), **overrides)
        return ApexArena(player_id, seed, config=cfg, strategy=name)
    return factory


EXTRA = {
    **FAMILIES,
    "apex_final": _final,                              # models/final_config.json (= the live bot)
    "apex_v1": _from_file("models/final_config_v1.json", "apex_v1"),            # E10 config (fixed mu)
    "apex_adaptive": _from_file("models/adaptive_config.json", "apex_adaptive"),  # E15 candidate
    "apex_adaptive2": _from_file("models/adaptive_config2.json", "apex_adaptive2"),  # E15b: mu floor 26.5
    "apex_adaptive_mem": _from_file("models/adaptive_config.json", "apex_adaptive_mem", results_hands=300.0),
    "apex_e15b": _from_file("models/adaptive_config2.json", "apex_e15b"),               # = live bot before E17
    "apex_e17": _from_file("models/e17_config.json", "apex_e17"),                       # E17 bluff read (tuned)
    "apex_e17_sd": _from_file("models/e17_config.json", "apex_e17_sd", learn_noise=True),  # + showdown correction
    "apex_e17c": _from_file("models/e17c_config.json", "apex_e17c"),                     # E17 minus the heads-up floor (ablation)
    "apex": apex_variant("apex"),                      # current defaults (= best known)
    "apex_v0": apex_variant("apex_v0", **_V0),         # E3 "apex"
    "apex_port": apex_variant("apex_port", samples=400, learn_showdowns=False,
                              **{**_V0, "use_eta": False}),
    "apex_noeta": apex_variant("apex_noeta", **{**_V0, "use_eta": False}),
    "apex_400": apex_variant("apex_400", samples=400, **_V0),
    "apex_8000": apex_variant("apex_8000", samples=8000, **_V0),
    "apex_tourn": apex_variant("apex_tourn", tournament=True, **_V0),
    "apex_sized": apex_variant("apex_sized", **{**_V0, "params": Params(preflop_allin_max_bb=25, allin_spr_max=1.5)}),
    "apex_sized_tourn": apex_variant("apex_sized_tourn", tournament=True,
                                     **{**_V0, "params": Params(preflop_allin_max_bb=25, allin_spr_max=1.5)}),
    "apex_sized_priors": apex_variant("apex_sized_priors", priors_path="models/priors.json",
                                      **{**_V0, "params": Params(preflop_allin_max_bb=25, allin_spr_max=1.5)}),
    "apex_hf_pluribus": apex_variant("apex_hf_pluribus", priors_path="models/priors_hf_pluribus.json"),
    "apex_hf_handhq": apex_variant("apex_hf_handhq", priors_path="models/priors_hf_handhq.json"),
    "apex_botpriors": apex_variant("apex_botpriors", priors_path="models/priors_e8.json"),
    "apex_end15": apex_variant("apex_end15", tournament=True, mu_me=20.0, opp_drift_weight=1.0, utility_last_hands=15),
    "apex_end30": apex_variant("apex_end30", tournament=True, mu_me=20.0, opp_drift_weight=1.0, utility_last_hands=30),
    "apex_s500": apex_variant("apex_s500", samples=500),
    "apex_s8000": apex_variant("apex_s8000", samples=8000),
    "apex_mu40": apex_variant("apex_mu40", tournament=True, mu_me=40.0, opp_drift_weight=0.5),
    "apex_mu80": apex_variant("apex_mu80", tournament=True, mu_me=80.0, opp_drift_weight=1.0),
    "apex_abs": apex_variant("apex_abs", reraise_situations=False, pf_absolute=True, adaptive_width=False, use_eta=True,
                             params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_abs_noeta": apex_variant("apex_abs_noeta", reraise_situations=False, pf_absolute=True, use_eta=False, adaptive_width=False,
                                   params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_abs_w": apex_variant("apex_abs_w", reraise_situations=False, pf_absolute=True, adaptive_width=True, use_eta=True,
                               params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_abs_w_noeta": apex_variant("apex_abs_w_noeta", reraise_situations=False, pf_absolute=True, adaptive_width=True, use_eta=False,
                                     params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_fix": apex_variant("apex_fix", pf_absolute=True, adaptive_width=True, use_eta=False,
                             reraise_situations=False, params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_fix_mu40": apex_variant("apex_fix_mu40", pf_absolute=True, adaptive_width=True, use_eta=False,
                                  reraise_situations=False, tournament=True, mu_me=40.0, opp_drift_weight=0.5,
                                  params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_abs_mu40": apex_variant("apex_abs_mu40", reraise_situations=False, pf_absolute=True, tournament=True, mu_me=40.0,
                                  opp_drift_weight=0.5, params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_sized_pf": apex_variant("apex_sized_pf", pushfold=True,
                                  **{**_V0, "params": Params(preflop_allin_max_bb=25, allin_spr_max=1.5)}),
    "apex_st_mu20": apex_variant("apex_st_mu20", tournament=True, mu_me=20.0, opp_drift_weight=0.5,
                                 **{**_V0, "params": Params(preflop_allin_max_bb=25, allin_spr_max=1.5)}),
    "apex_st_mu40": apex_variant("apex_st_mu40", tournament=True, mu_me=40.0, opp_drift_weight=0.5,
                                 **{**_V0, "params": Params(preflop_allin_max_bb=25, allin_spr_max=1.5)}),
}
