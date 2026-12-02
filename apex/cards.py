"""
Cards as ints 0..51 (rank = c >> 2, 0 = deuce .. 12 = ace; suit = c & 3: hearts, diamonds,
clubs, spades) — the encoding shared with apex_core and the RangeEV bot.

COMBOS[i] = (low, high) for the 1326 two-card hands, in apex_core's order.
"""

import numpy as np

from .preflop_data import PREFLOP_EQUITY

SUITS = ("hearts", "diamonds", "clubs", "spades")
SUIT_INDEX = {s: i for i, s in enumerate(SUITS)}
RANKS = "23456789TJQKA"

COMBOS = np.array([(a, b) for a in range(52) for b in range(a + 1, 52)], dtype=np.int16)
NUM_COMBOS = len(COMBOS)
COMBO_INDEX = {(int(a), int(b)): i for i, (a, b) in enumerate(COMBOS)}

# CARD_IN_COMBO[c] = boolean mask of the combos that contain card c.
CARD_IN_COMBO = np.zeros((52, NUM_COMBOS), dtype=bool)
for _i, (_a, _b) in enumerate(COMBOS):
    CARD_IN_COMBO[_a, _i] = True
    CARD_IN_COMBO[_b, _i] = True


def from_server(card):
    """Server card dict -> int, or None when hidden ('?') or missing."""
    if not card or card.get("rank") in (None, "?"):
        return None
    return (int(card["rank"]) - 2) * 4 + SUIT_INDEX[card["suit"]]


def to_server(c):
    rank = (c >> 2) + 2
    suit = SUITS[c & 3]
    label = {11: "J", 12: "Q", 13: "K", 14: "A"}.get(rank, str(rank)) + suit[0].upper()
    return {"rank": rank, "suit": suit, "label": label}


def parse(text):
    """'Ah Kd' -> [int, int]."""
    return [RANKS.index(t[0].upper()) * 4 + "hdcs".index(t[1].lower()) for t in text.split()]


def label(c):
    return RANKS[c >> 2] + "hdcs"[c & 3]


def combo_class(a, b):
    ra, rb = a >> 2, b >> 2
    if ra < rb:
        ra, rb = rb, ra
    if ra == rb:
        return RANKS[ra] * 2
    return RANKS[ra] + RANKS[rb] + ("s" if (a & 3) == (b & 3) else "o")


def live_mask(dead):
    """Boolean mask of combos that use none of the dead cards."""
    if not dead:
        return np.ones(NUM_COMBOS, dtype=bool)
    return ~CARD_IN_COMBO[list(dead)].any(axis=0)


# Preflop strength of every combo: all-in equity vs one random hand (RangeEV's order).
PREFLOP_STRENGTH = np.array([PREFLOP_EQUITY[combo_class(int(a), int(b))] for a, b in COMBOS], dtype=np.float32)

# Percentile (0 weakest .. 1 strongest) of each combo among all 1326 by preflop strength.
_order = np.argsort(PREFLOP_STRENGTH, kind="stable")
PREFLOP_PERCENTILE = np.empty(NUM_COMBOS, dtype=np.float32)
_vals = PREFLOP_STRENGTH[_order]
_start = 0
while _start < NUM_COMBOS:
    _end = _start
    while _end < NUM_COMBOS and _vals[_end] == _vals[_start]:
        _end += 1
    PREFLOP_PERCENTILE[_order[_start:_end]] = (_start + (_end - _start) / 2) / NUM_COMBOS
    _start = _end
