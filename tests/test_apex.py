"""Apex bot: plays legal actions, never silently falls back, learns opponents."""

from arena.match import MatchConfig, MatchRunner
from arena.registry import make_bot


def test_apex_never_errors_or_plays_illegal():
    bots = [make_bot(n, f"S{i}", seed=i) for i, n in enumerate(
        ["apex", "maniac", "calling_station", "nit", "random_bot", "v2"])]
    for seed in range(6):
        result = MatchRunner(bots).play(seed)
        hero = result.seats[0]
        assert hero.errors == 0, hero.problems
        assert hero.illegal == 0, hero.problems
        assert hero.timeouts == 0
    assert bots[0].bot.internal_errors == 0
    # it learned something about every opponent
    assert len(bots[0].bot.models) == 5


def test_apex_short_allin_reopen_rule_and_heads_up():
    for seed in range(4):
        bots = [make_bot(n, f"S{i}", seed=i) for i, n in enumerate(["apex", "random_bot"])]
        result = MatchRunner(bots, MatchConfig(starting_stack=300)).play(seed)
        assert result.seats[0].illegal == 0 and result.seats[0].errors == 0


def test_apex_handles_large_tables():
    """The server allows up to 20 players; the core must accept >9 opponents."""
    import numpy as np
    import apex_core
    w = np.ones((15, 1326), dtype=np.float32)
    my, opp, combos = apex_core.simulate([48, 49], [], w, 2000, 1)
    assert opp.shape == (2000, 15)
    names = ["apex"] + ["calling_station", "nit", "gen_eq", "maniac", "v2"] * 2
    bots = [make_bot(n, f"S{i}", seed=i) for i, n in enumerate(names)]
    result = MatchRunner(bots, MatchConfig(max_hands=30)).play(1)
    assert result.seats[0].errors == 0 and result.seats[0].illegal == 0
