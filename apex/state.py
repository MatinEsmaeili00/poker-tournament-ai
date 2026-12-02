"""
Read a server state message (engine.snapshot + table controls) into plain objects.
Based on RangeEV's state.py, plus the match-progress fields the tournament logic needs.
"""

from dataclasses import dataclass, field

from .cards import from_server

STREETS = ("PREFLOP", "FLOP", "TURN", "RIVER")
BOARD_SIZE = {"PREFLOP": 0, "FLOP": 3, "TURN": 4, "RIVER": 5}


@dataclass
class Seat:
    pid: str
    stack: int
    bet: int                  # chips put in on this street
    folded: bool
    all_in: bool
    connected: bool
    dealt: bool               # dealt into this hand
    profit_loss: int          # settled match result (changes only at payouts)
    contribution: int         # chips put in this hand (all streets)
    hole: list | None         # visible hole cards (ours, or anyone's at showdown)
    hands_played: int = 0     # settled hands this match (public)

    @property
    def can_act(self):
        return self.dealt and not self.folded and not self.all_in and self.connected

    @property
    def total(self):
        """Chips owned before this hand's pot is settled (stack + this hand's contribution)."""
        return self.stack + self.contribution


@dataclass
class Table:
    phase: str
    hand_number: int
    hands_completed: int
    max_hands: int
    match_complete: bool
    current_turn: str | None
    dealer: str | None
    small_blind_player: str | None
    big_blind_player: str | None
    pot: int
    current_bet: int
    minimum_raise: int
    small_blind: int
    big_blind: int
    starting_stack: int
    board: list
    order: list
    last_action: dict | None
    seats: dict = field(default_factory=dict)

    def next_in_order(self, pid, predicate):
        if pid not in self.order:
            return None
        n = len(self.order)
        start = self.order.index(pid)
        for offset in range(1, n + 1):
            candidate = self.order[(start + offset) % n]
            if predicate(self.seats[candidate]):
                return candidate
        return None


def read_table(payload):
    starting_stack = payload.get("starting_stack", 1000)
    seats, order = {}, []
    for p in payload.get("players") or []:
        cards = p.get("hole_cards") or []
        visible = [from_server(c) for c in cards]
        hole = visible if len(visible) == 2 and None not in visible else None
        profit_loss = p.get("profit_loss", 0)
        stack = p["stack"]
        seats[p["id"]] = Seat(
            pid=p["id"], stack=stack, bet=p.get("bet", 0), folded=p.get("folded", False),
            all_in=p.get("all_in", False), connected=p.get("connected", True), dealt=len(cards) == 2,
            profit_loss=profit_loss, contribution=max(0, starting_stack + profit_loss - stack), hole=hole,
            hands_played=p.get("hands_played", 0))
        order.append(p["id"])
    board = [from_server(c) for c in payload.get("community_cards") or []]
    return Table(
        phase=payload.get("phase", "WAITING"), hand_number=payload.get("hand_number", 0),
        hands_completed=payload.get("hands_completed", 0), max_hands=payload.get("max_hands", 100),
        match_complete=payload.get("match_complete", False), current_turn=payload.get("current_turn"),
        dealer=payload.get("dealer"), small_blind_player=payload.get("small_blind_player"),
        big_blind_player=payload.get("big_blind_player"), pot=payload.get("pot", 0),
        current_bet=payload.get("current_bet", 0), minimum_raise=payload.get("minimum_raise", 0),
        small_blind=payload.get("small_blind", 10), big_blind=payload.get("big_blind", 20),
        starting_stack=starting_stack, board=[c for c in board if c is not None], order=order,
        last_action=payload.get("last_action"), seats=seats)
