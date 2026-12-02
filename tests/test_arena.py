"""Arena correctness: the benchmark must follow the server's rules exactly."""

import time

import pytest

from arena.botapi import ArenaBot
from arena.match import MatchConfig, MatchRunner
from arena.registry import make_bot


class Illegal(ArenaBot):
    strategy = "illegal"

    def decide(self, payload):
        return ("raise", 1)          # never a legal raise target


class Crasher(ArenaBot):
    strategy = "crasher"

    def decide(self, payload):
        raise ZeroDivisionError("boom")


class Sleeper(ArenaBot):
    strategy = "sleeper"

    def decide(self, payload):
        time.sleep(0.03)
        return ("call", 0)


class Recorder(ArenaBot):
    """Checks what a bot is allowed to see."""
    strategy = "recorder"
    wants_broadcasts = True

    def __init__(self, player_id, seed=None):
        super().__init__(player_id, seed)
        self.leaks = 0
        self.seen = 0

    def observe(self, payload):
        self.seen += 1
        for p in payload["players"]:
            if p["id"] != self.player_id and payload["phase"] != "SHOWDOWN":
                if any(c["rank"] != "?" for c in p["hole_cards"]):
                    self.leaks += 1

    def decide(self, payload):
        me = next(p for p in payload["players"] if p["id"] == self.player_id)
        return ("check", 0) if me["bet"] == payload["current_bet"] else ("call", 0)


def lineup(names):
    return [make_bot(n, f"S{i}", seed=i) for i, n in enumerate(names)]


def test_chips_conserved_and_winner_has_most_chips():
    bots = lineup(["rangeev", "v2", "maniac", "calling_station", "nit", "random_bot"])
    for seed in range(5):
        result = MatchRunner(bots).play(seed)
        stacks = [s.final_stack for s in result.seats]
        assert sum(stacks) == 6000
        assert abs(sum(s.win_share for s in result.seats) - 1.0) < 1e-9
        for s in result.seats:
            assert (s.win_share > 0) == (s.final_stack == max(stacks))
        assert result.hands <= 100


def test_deterministic_with_seed():
    names = ["calling_station", "maniac", "fold_bot", "stab_bot", "calling_station", "fold_bot"]
    a = MatchRunner(lineup(names)).play(42)
    b = MatchRunner(lineup(names)).play(42)
    assert [s.final_stack for s in a.seats] == [s.final_stack for s in b.seats]


def test_illegal_crash_timeout_fallbacks():
    bots = [Illegal("A"), Crasher("B"), Sleeper("C"), make_bot("calling_station", "D")]
    result = MatchRunner(bots, MatchConfig(timeout=0.01, max_hands=20)).play(1)
    seats = {s.player_id: s for s in result.seats}
    assert seats["A"].illegal == seats["A"].decisions > 0
    assert seats["B"].errors == seats["B"].decisions > 0
    assert seats["C"].timeouts == seats["C"].decisions > 0
    assert sum(s.final_stack for s in result.seats) == 4000


def test_hidden_cards_never_leak_before_showdown():
    bots = [Recorder(f"R{i}") for i in range(6)]
    MatchRunner(bots, MatchConfig(max_hands=30)).play(3)
    assert sum(b.seen for b in bots) > 0
    assert sum(b.leaks for b in bots) == 0


@pytest.mark.parametrize("name", ["v1", "v2", "rangeev", "mirror", "nit", "random_bot", "stab_bot",
                                  "mirror_loose", "mirror_tight", "fold_bot", "maniac", "calling_station"])
def test_every_legacy_bot_runs(name):
    bots = lineup([name, "calling_station", "nit"])
    result = MatchRunner(bots, MatchConfig(max_hands=15)).play(5)
    assert result.seats[0].errors == 0


@pytest.mark.parametrize("name", ["gen_eq", "gen_chart", "gen_shove", "gen_lag", "gen_passive", "gen_eq1", "gen_tilt"])
def test_generated_bots_are_legal(name):
    for seed in range(3):
        bots = lineup([name, name, "maniac", "random_bot", name, "calling_station"])
        result = MatchRunner(bots, MatchConfig(max_hands=60)).play(seed)
        for s in result.seats:
            if s.strategy == name:
                assert s.errors == 0 and s.illegal == 0, s.problems
