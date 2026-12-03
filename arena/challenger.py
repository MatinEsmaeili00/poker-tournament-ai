"""
Seat the CSC 4444 challenger bot (GavinCouch/csc4444-poker-challenger) in the arena.

Its code is NOT copied here (that repository has no license): it is loaded from a local
checkout, found at $CHALLENGER_DIR, ../csc4444-poker-challenger or ../repos/csc4444-poker-challenger.
If no checkout is found, the names below are simply not registered.

The challenger's package is called `bot`, which collides with the vendored V2 `bot` package,
so it is loaded under the package name `gavin_bot`. The adapter does what the challenger's own
WebSocket client does: observe() every state broadcast, decide() on its turn. It also replays
the lobby state (hand 0) that the live server broadcasts after Restart, which the arena skips.
(Adapter from the apex-vs-challenger benchmark.)
"""

import importlib.util
import os
import sys
from pathlib import Path

PACKAGE = "gavin_bot"
ROOT = Path(__file__).resolve().parent.parent


def find_checkout():
    candidates = [os.environ.get("CHALLENGER_DIR"), ROOT.parent / "csc4444-poker-challenger",
                  ROOT.parent / "repos" / "csc4444-poker-challenger"]
    for c in candidates:
        if c and (Path(c) / "bot" / "tournament.py").is_file():
            return Path(c).resolve()
    return None


def load(root):
    if PACKAGE in sys.modules:
        return sys.modules[PACKAGE]
    pkg_dir = Path(root) / "bot"
    spec = importlib.util.spec_from_file_location(PACKAGE, pkg_dir / "__init__.py",
                                                  submodule_search_locations=[str(pkg_dir)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[PACKAGE] = module
    spec.loader.exec_module(module)
    from gavin_bot.equity import kernel  # noqa: E402
    kernel()  # compile the C kernel before workers fork
    return module


def factories():
    root = find_checkout()
    if root is None:
        return {}
    try:
        load(root)
        from gavin_bot.strategy import PokerBot
        from gavin_bot.tournament import TournamentBot
    except Exception:            # missing compiler, changed layout: just leave it out
        return {}
    from .botapi import ArenaBot

    class ChallengerArena(ArenaBot):
        wants_broadcasts = True

        def __init__(self, player_id, seed=None, policy=TournamentBot, strategy="gavin"):
            super().__init__(player_id, seed)
            self.strategy = strategy
            self.bot = policy(player_id, seed=4444 if seed is None else seed)
            self.completed = None

        def _lobby_on_restart(self, payload):
            done = payload["hands_completed"]
            if self.completed is not None and done < self.completed:
                self.bot.observe({**payload, "hand_number": 0, "phase": "WAITING", "current_turn": None,
                                  "community_cards": [], "last_action": None})
            self.completed = done

        def observe(self, payload):
            self._lobby_on_restart(payload)
            self.bot.observe(payload)

        def decide(self, payload):
            self._lobby_on_restart(payload)
            choice = self.bot.decide(payload)
            action = choice["action"]
            return (action, int(choice["amount"])) if action == "raise" else (action, 0)

    return {
        "gavin": lambda pid, seed=None: ChallengerArena(pid, seed, TournamentBot, "gavin"),
        "gavin_orig": lambda pid, seed=None: ChallengerArena(pid, seed, PokerBot, "gavin_orig"),
    }
