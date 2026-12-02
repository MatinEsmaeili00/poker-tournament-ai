"""
The interface every bot in the arena implements.

The arena behaves like server.py: after every event (deal, accepted action, showdown,
payout) each bot that wants broadcasts receives its own snapshot through `observe`.
When it is a bot's turn, `decide` receives the snapshot that announced the turn and must
return (action, amount) exactly as the bot would send it over the WebSocket.
"""


class ArenaBot:
    #: True -> observe() is called with every broadcast (as on the live server).
    wants_broadcasts = False
    #: Display name of the strategy (seat ids are assigned by the arena).
    strategy = "base"

    def __init__(self, player_id, seed=None):
        self.player_id = player_id
        self.seed = seed

    def observe(self, payload):
        """Every state broadcast (only if wants_broadcasts)."""

    def decide(self, payload):
        """Return (action, amount). amount is the street-total target for bet/raise, else 0."""
        raise NotImplementedError

    def close(self):
        """Release resources (threads, processes) at the end of a match series."""
