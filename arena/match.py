"""
Play matches on the official engine with the same event flow as server.py.

server.py                                   this module
-----------------------------------------   ------------------------------------------
start_hand() + broadcast_state()            engine.start_hand(); _broadcast()
bot acts on the state announcing its turn   bot.decide(snapshot), timed
illegal action -> rejected, turn kept;      counted as illegal; the turn then expires:
  the 5 s timer expires -> check/fold         check if free, else fold (server rule)
decision slower than the timeout            counted as timeout; check/fold applied
bot crash / disconnect                      counted as error; check/fold applied
                                            (on the live server a crash disconnects
                                             the bot and forfeits the match: we count it)
contested pot -> SHOWDOWN broadcast,        _broadcast() at SHOWDOWN, then
  finalize_showdown() -> broadcast            finalize_showdown(); _broadcast()
match ends: max_hands or < 2 bankrolls      engine.match_complete
highest chip total wins                     win_share = 1/k among the k tied leaders

A "series" keeps the same bot objects for several matches, like the instructor pressing
Restart match (same seats, fresh stacks, hand_number back to 0).
"""

import json
import random
import time
from dataclasses import dataclass, field

from .official import SeededEngine, table_controls


@dataclass
class MatchConfig:
    starting_stack: int = 1000
    small_blind: int = 10
    big_blind: int = 20
    max_hands: int = 100
    timeout: float = 5.0          # server turn timeout (seconds)
    enforce_timeout: bool = True  # apply check/fold when a decision is slower than timeout
    record_stacks: bool = False   # keep every seat's stack at the start of each hand


@dataclass
class SeatResult:
    seat: int
    player_id: str
    strategy: str
    final_stack: int = 0
    win_share: float = 0.0
    rank: float = 0.0
    busted: bool = False
    hands_dealt: int = 0
    net: int = 0
    decisions: int = 0
    times: list = field(default_factory=list)   # decision seconds
    illegal: int = 0
    timeouts: int = 0
    errors: int = 0
    problems: dict = field(default_factory=dict)  # message -> count
    extra: dict = field(default_factory=dict)     # bot.report() at match end (e.g. Apex's table read)


@dataclass
class MatchResult:
    seed: int
    hands: int
    seats: list
    stacks: list = field(default_factory=list)   # [hand_number, [stack per seat]] at hand start


def _copy(payload):
    return json.loads(json.dumps(payload))


class MatchRunner:
    def __init__(self, bots, cfg=None):
        """bots: list of ArenaBot in seat (join) order; ids must be unique."""
        self.bots = bots
        self.cfg = cfg or MatchConfig()
        ids = [b.player_id for b in bots]
        if len(set(ids)) != len(ids):
            raise ValueError("player ids must be unique")

    def _snapshot(self, engine, pid):
        payload = engine.snapshot(pid)
        payload.update(table_controls(engine))
        return _copy(payload)

    def _broadcast(self, engine):
        for bot in self.bots:
            if bot.wants_broadcasts:
                try:
                    bot.observe(self._snapshot(engine, bot.player_id))
                except Exception as error:  # a crash while observing is still a crash
                    res = self._results[bot.player_id]
                    res.errors += 1
                    key = f"observe error: {error!r}"[:160]
                    res.problems[key] = res.problems.get(key, 0) + 1

    def play(self, seed):
        cfg = self.cfg
        engine = SeededEngine(random.Random(seed), starting_stack=cfg.starting_stack,
                              small_blind=cfg.small_blind, big_blind=cfg.big_blind,
                              max_hands=cfg.max_hands, max_players=max(2, len(self.bots)))
        self._results = {}
        for i, bot in enumerate(self.bots):
            engine.add_player(bot.player_id, bot.player_id)
            self._results[bot.player_id] = SeatResult(i, bot.player_id, bot.strategy)
        by_id = {b.player_id: b for b in self.bots}
        internal_start = {b.player_id: getattr(b, "internal_errors", 0) for b in self.bots}

        trajectory = []
        while not engine.match_complete and engine.can_start_hand():
            if cfg.record_stacks:
                trajectory.append([engine.hand_number + 1, [engine.players[b.player_id].stack for b in self.bots]])
            engine.start_hand()
            for pid, player in engine.players.items():
                if player.hole_cards:
                    self._results[pid].hands_dealt += 1
            self._broadcast(engine)
            guard = 0
            while engine.phase not in ("WAITING", "SHOWDOWN"):
                guard += 1
                if guard > 1000:
                    raise RuntimeError("hand did not finish")
                pid = engine.current_turn
                self._turn(engine, by_id[pid])
                self._broadcast(engine)
            if engine.phase == "SHOWDOWN":
                engine.finalize_showdown()
                self._broadcast(engine)

        for bot in self.bots:              # exceptions a bot caught itself (it fell back to check/fold)
            caught = getattr(bot, "internal_errors", 0) - internal_start[bot.player_id]
            if caught:
                res = self._results[bot.player_id]
                res.errors += caught
                res.problems["internal fallback"] = res.problems.get("internal fallback", 0) + caught
        for bot in self.bots:
            report = getattr(bot, "report", None)
            if report is not None:
                try:
                    self._results[bot.player_id].extra = report() or {}
                except Exception:
                    pass
        stacks = {pid: p.stack for pid, p in engine.players.items()}
        best = max(stacks.values())
        leaders = [pid for pid, s in stacks.items() if s == best]
        ordered = sorted(stacks.values(), reverse=True)
        for pid, res in self._results.items():
            s = stacks[pid]
            res.final_stack = s
            res.net = s - cfg.starting_stack
            res.busted = s == 0
            res.win_share = 1.0 / len(leaders) if pid in leaders else 0.0
            first = ordered.index(s)
            last = len(ordered) - 1 - ordered[::-1].index(s)
            res.rank = (first + last) / 2 + 1
        return MatchResult(seed, engine.hands_completed, [self._results[b.player_id] for b in self.bots], trajectory)

    def _turn(self, engine, bot):
        res = self._results[bot.player_id]
        payload = self._snapshot(engine, bot.player_id)
        start = time.perf_counter()
        action, amount, failed = None, 0, None
        try:
            action, amount = bot.decide(payload)
        except Exception as error:
            failed = f"decide error: {error!r}"[:160]
        elapsed = time.perf_counter() - start
        res.decisions += 1
        res.times.append(elapsed)

        if failed:
            res.errors += 1
        elif self.cfg.enforce_timeout and elapsed > self.cfg.timeout:
            res.timeouts += 1
            failed = "timeout"
        else:
            result = engine.place_action(bot.player_id, action, amount)
            if result["ok"]:
                return
            res.illegal += 1
            failed = f"illegal {action}: {result['error']}"
        res.problems[failed] = res.problems.get(failed, 0) + 1

        # The server's timeout rule: check if allowed, otherwise fold.
        player = engine.players[bot.player_id]
        fallback = "check" if player.bet == engine.current_bet else "fold"
        result = engine.place_action(bot.player_id, fallback)
        if not result["ok"]:
            raise RuntimeError(f"server fallback rejected: {result['error']}")
