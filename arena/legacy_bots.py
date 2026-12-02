"""
Adapters for the EXISTING bots (vendored unchanged in ./legacy, see legacy/README.md).

Each adapter does exactly what that bot's own WebSocket client does with a state
message, minus the network:

  v1 (team Monte Carlo)  parse_state -> monte_carlo_equity(vs random hands) -> choose_action
  v2 (Bot V2)            observe(every broadcast); parse_state -> PokerBot.choose_action
  rangeev                RangeEVBot.observe(every broadcast); RangeEVBot.decide
  test strategies        parse_state -> [equity] -> choose_action
"""

import sys
from pathlib import Path

from .botapi import ArenaBot

ROOT = Path(__file__).resolve().parent.parent
for sub in ("legacy/v2", "legacy/rangeev"):
    path = str(ROOT / sub)
    if path not in sys.path:
        sys.path.insert(0, path)

from bot.decision import PokerBot  # noqa: E402  (Bot V2)
from bot.equity import monte_carlo_equity  # noqa: E402
from bot.state import parse_state  # noqa: E402
from rangeev.bot import RangeEVBot as _RangeEVBot  # noqa: E402
from testing.strategies import (calling_station, fold_bot, maniac, mirror,  # noqa: E402
                                mirror_loose, mirror_tight, montecarlo_v1, nit,
                                random_bot, stab_bot)

# Monte Carlo samples for bots that use "equity vs random hands". The team client uses
# 3000/3000/2000/2000 per street; LEGACY_SIMS trades a little accuracy (+/-2%) for speed.
PRODUCTION_SIMS = {"PREFLOP": 3000, "FLOP": 3000, "TURN": 2000, "RIVER": 2000}


def _out(action, amount):
    return (action, int(amount)) if action == "raise" else (action, 0)


class StrategyBot(ArenaBot):
    """A choose_action(st, equity) function from the team repo."""

    def __init__(self, player_id, seed=None, fn=None, uses_equity=False, sims=400, strategy="?"):
        super().__init__(player_id, seed)
        self.fn = fn
        self.uses_equity = uses_equity
        self.sims = sims
        self.strategy = strategy

    def decide(self, payload):
        st = parse_state(payload, self.player_id)
        equity = None
        if self.uses_equity:
            n = PRODUCTION_SIMS[st.phase] if self.sims == "production" else self.sims
            equity = monte_carlo_equity(st.hole, st.community, max(st.opp_count, 1), n_sims=n)
        return _out(*self.fn(st, equity))


class V2Bot(ArenaBot):
    wants_broadcasts = True
    strategy = "v2"

    def __init__(self, player_id, seed=None):
        super().__init__(player_id, seed)
        self.bot = PokerBot(player_id)

    def observe(self, payload):
        self.bot.observe(payload)

    def decide(self, payload):
        st = parse_state(payload, self.player_id)
        return _out(*self.bot.choose_action(st))


class RangeEV(ArenaBot):
    wants_broadcasts = True
    strategy = "rangeev"

    def __init__(self, player_id, seed=None, sims=400):
        super().__init__(player_id, seed)
        self.bot = _RangeEVBot(player_id, sims=sims, seed=seed)

    def observe(self, payload):
        self.bot.observe(payload)

    def decide(self, payload):
        return _out(*self.bot.decide(payload))


def _strategy(fn, uses_equity, name, sims=400):
    def factory(player_id, seed=None):
        return StrategyBot(player_id, seed, fn=fn, uses_equity=uses_equity, sims=sims, strategy=name)
    return factory


LEGACY = {
    "v1": _strategy(montecarlo_v1.choose_action, True, "v1", sims=500),
    "v2": V2Bot,
    "rangeev": RangeEV,
    "calling_station": _strategy(calling_station.choose_action, False, "calling_station"),
    "fold_bot": _strategy(fold_bot.choose_action, False, "fold_bot"),
    "maniac": _strategy(maniac.choose_action, False, "maniac"),
    "mirror": _strategy(mirror.make_strategy(), True, "mirror", sims=300),
    "mirror_loose": _strategy(mirror_loose.choose_action, True, "mirror_loose", sims=300),
    "mirror_tight": _strategy(mirror_tight.choose_action, True, "mirror_tight", sims=300),
    "nit": _strategy(nit.choose_action, True, "nit", sims=300),
    "random_bot": _strategy(random_bot.choose_action, False, "random_bot"),
    "stab_bot": _strategy(stab_bot.choose_action, False, "stab_bot"),
}
