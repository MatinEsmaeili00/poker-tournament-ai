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


def test_continue_scale_moves_fold_equity():
    """E17b bluff knob: continue_scale scales every opponent's P(continue) when we consider a bet."""
    from types import SimpleNamespace
    import numpy as np
    from apex.decision import Opp, Params, evaluate

    rng = np.random.default_rng(1)
    n = 400
    table = SimpleNamespace(phase="RIVER", pot=200, current_bet=0, big_blind=20, minimum_raise=20)
    me = SimpleNamespace(bet=0, stack=800)
    model = SimpleNamespace(continue_probability=lambda situation, price: 0.5)
    opp = Opp("x", bet=0, stack=800, can_act=True, u=np.linspace(0, 1, 1326, dtype=np.float32), model=model)
    my, theirs = np.zeros(n, dtype=np.int64), rng.integers(1, 1000, (n, 1))   # we always lose a showdown
    combos = rng.integers(0, 1326, (n, 1))

    def raises(scale):
        out = evaluate(table, me, [opp], my, theirs, combos, False, True, Params(continue_scale=scale))
        return [v for (a, _), v in zip(out.actions, out.samples) if a == "raise"]

    assert all(np.all(v == 200) for v in raises(0.0))          # nobody continues: every bet takes the pot
    base, bluffier = raises(1.0), raises(0.7)
    assert all(b.mean() > a.mean() for a, b in zip(base, bluffier))   # a pure bluff looks better when they fold more
    assert Params().continue_scale == 1.0
