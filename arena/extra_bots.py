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


def apex_variant(name, **overrides):
    def factory(player_id, seed=None):
        return ApexArena(player_id, seed, config=replace(Config(), **overrides), strategy=name)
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
    "apex_st_mu20": apex_variant("apex_st_mu20", tournament=True, mu_me=20.0, opp_drift_weight=0.5,
                                 params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
    "apex_st_mu40": apex_variant("apex_st_mu40", tournament=True, mu_me=40.0, opp_drift_weight=0.5,
                                 params=Params(preflop_allin_max_bb=25, allin_spr_max=1.5)),
}
