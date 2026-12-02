"""
Load the OFFICIAL PokerEngine from ./official/ai-poker-server (see scripts/get_engine.py).

The only addition is SeededEngine: it overrides `_build_deck` so the shuffle comes from a
private random.Random. The official engine shuffles with the global `random` module, which
the legacy bots also use for their Monte Carlo sampling; without this, the cards dealt would
depend on how many samples each bot drew. Every rule is inherited unchanged.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OFFICIAL_DIR = ROOT / "official" / "ai-poker-server"

if not (OFFICIAL_DIR / "app" / "engine.py").exists():
    raise ModuleNotFoundError(
        "The official server is missing. Fetch it once with:\n    python scripts/get_engine.py")

if str(OFFICIAL_DIR) not in sys.path:
    sys.path.insert(0, str(OFFICIAL_DIR))

from app.engine import Card, PokerEngine, Suit  # noqa: E402  (official code, unchanged)


class SeededEngine(PokerEngine):
    """Official engine; the deck shuffle uses its own seeded generator."""

    def __init__(self, deck_rng, **kwargs):
        super().__init__(**kwargs)
        self.deck_rng = deck_rng

    def _build_deck(self):
        deck = [Card(rank, suit) for suit in Suit for rank in range(2, 15)]
        self.deck_rng.shuffle(deck)
        return deck


def table_controls(engine):
    """The fields server.py adds to every state message (values as in continuous play)."""
    return {"can_start": engine.can_start_hand(), "running": True, "paused": False,
            "speed": {"action_delay": 0.0, "showdown_reveal": 0.0}}


__all__ = ["Card", "PokerEngine", "SeededEngine", "Suit", "table_controls"]
