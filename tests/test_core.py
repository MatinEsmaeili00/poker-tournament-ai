"""apex_core must agree exactly with the official engine and with RangeEV's Python code."""

import random
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest

import apex_core
from arena.official import Card, PokerEngine, Suit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "legacy" / "rangeev"))
from rangeev import ranges as rv_ranges  # noqa: E402
from rangeev.evaluator import evaluate_with, prepare_board  # noqa: E402

SUITS = [Suit.HEARTS, Suit.DIAMONDS, Suit.CLUBS, Suit.SPADES]   # same order as our suit index


def to_card(c):
    return Card((c >> 2) + 2, SUITS[c & 3])


def pack(cat, kickers):
    v = cat
    for i in range(5):
        v = (v << 4) | (kickers[i] if i < len(kickers) else 0)
    return v


@pytest.mark.parametrize("size", [5, 6, 7])
def test_evaluator_matches_official_engine(size):
    rng = random.Random(size)
    for _ in range(15000):
        cards = rng.sample(range(52), size)
        cat, kick = PokerEngine.evaluate_best_hand([to_card(c) for c in cards])
        assert apex_core.eval_cards(cards) == pack(cat, kick), cards


def test_eval_batch_matches_single():
    rng = np.random.default_rng(1)
    hands = np.array([rng.choice(52, 7, replace=False) for _ in range(2000)], dtype=np.uint8)
    batch = apex_core.eval_batch(hands)
    assert all(batch[i] == apex_core.eval_cards(list(map(int, h))) for i, h in enumerate(hands))


def test_matches_rangeev_evaluator():
    rng = random.Random(3)
    for _ in range(20000):
        cards = rng.sample(range(52), 7)
        assert apex_core.eval_cards(cards) == evaluate_with(prepare_board(cards[2:]), cards[0], cards[1])


@pytest.mark.parametrize("n_board", [3, 4, 5])
def test_board_strength_matches_rangeev(n_board):
    rng = random.Random(n_board)
    for _ in range(20):
        board = rng.sample(range(52), n_board)
        ours = apex_core.board_strength(board)
        theirs, _ = rv_ranges.board_strength.__wrapped__(tuple(board))
        assert np.allclose(ours, np.array(theirs, dtype=np.float32), atol=1e-6)


def test_range_percentiles_match_rangeev():
    rng = random.Random(9)
    board = rng.sample(range(52), 3)
    weights = [rng.random() if rng.random() < 0.7 else 0.0 for _ in range(1326)]
    strength = apex_core.board_strength(board)
    ours = apex_core.range_percentiles(np.array(weights, dtype=np.float32), strength)
    theirs = rv_ranges.percentiles(weights, board)
    assert np.allclose(ours, theirs, atol=1e-5)


def exact_equity(hero, board, villain_combos):
    """Exact equity vs a uniform list of villain combos by full enumeration."""
    total = count = 0.0
    for a, b in villain_combos:
        if len({a, b} & set(hero + board)):
            continue
        rest = [c for c in range(52) if c not in set(hero + board + [a, b])]
        for run in combinations(rest, 5 - len(board)):
            full = board + list(run)
            mine = apex_core.eval_cards(hero + full)
            theirs = apex_core.eval_cards([a, b] + full)
            total += 1.0 if mine > theirs else 0.5 if mine == theirs else 0.0
            count += 1
    return total / count


def test_simulate_matches_exact_enumeration():
    hero = [51, 47]                      # As Ks
    board = [44, 30, 5]                  # Qh 9c 3d (flop)
    villains = [(40, 41), (40, 42), (41, 43), (8, 9)]   # JJ x3, 4h4d
    weights = np.zeros((1, 1326), dtype=np.float32)
    combos = [(a, b) for a in range(52) for b in range(a + 1, 52)]
    for v in villains:
        weights[0, combos.index(v)] = 1.0
    my, opp, idx = apex_core.simulate(hero, board, weights, 200000, 5, 4)
    mc = np.mean((my > opp[:, 0]) + 0.5 * (my == opp[:, 0]))
    assert abs(mc - exact_equity(hero, board, villains)) < 0.005
    assert set(np.unique(idx[:, 0])) == {combos.index(v) for v in villains}


def test_equity_vs_random_known_values():
    assert abs(apex_core.equity_vs_random([48, 49], [], 1, 400000, 1) - 0.8520) < 0.004   # AA vs 1
    assert abs(apex_core.equity_vs_random([0, 5], [], 1, 400000, 2) - 0.3230) < 0.004    # 32o vs 1
