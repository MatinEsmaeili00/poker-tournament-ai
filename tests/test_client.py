"""Fault injection for the live client: slow decisions, rejected actions, garbage messages."""

import asyncio
import json
import time

import pytest
import websockets

from apex.client import Client


def state(turn="me", current_bet=20, my_bet=0, hand=1, phase="PREFLOP"):
    card = {"rank": 14, "suit": "spades", "label": "AS"}
    card2 = {"rank": 13, "suit": "spades", "label": "KS"}
    hidden = {"rank": "?", "suit": "?", "label": "??"}
    return {"type": "state", "payload": {
        "phase": phase, "pot": 30 + my_bet, "community_cards": [], "current_turn": turn, "dealer": "opp",
        "small_blind_player": "opp", "big_blind_player": "me", "hand_number": hand, "last_action": None,
        "small_blind": 10, "big_blind": 20, "current_bet": current_bet, "minimum_raise": 20,
        "starting_stack": 1000, "max_hands": 100, "hands_completed": hand - 1, "match_complete": False,
        "players": [
            {"id": "me", "name": "me", "stack": 1000 - my_bet, "bet": my_bet, "folded": False, "all_in": False,
             "connected": True, "hole_cards": [card, card2], "profit_loss": 0, "hands_played": 0},
            {"id": "opp", "name": "opp", "stack": 1000 - current_bet, "bet": current_bet, "folded": False,
             "all_in": False, "connected": True, "hole_cards": [hidden, hidden], "profit_loss": 0, "hands_played": 0}]}}


async def run_scenario(tmp_path, script, budget=0.5, slow=None):
    """script(ws) drives the fake server; returns what the client sent."""
    received = []

    async def handler(ws):
        join = json.loads(await ws.recv())
        received.append(join)
        await script(ws, received)

    async with websockets.serve(handler, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        client = Client("me", f"ws://127.0.0.1:{port}", budget_s=budget, log_dir=tmp_path / "logs",
                        models_path=tmp_path / "models.json")
        if slow:
            original = client.bot.choose

            def slow_choose(table):
                time.sleep(slow)
                return original(table)
            client.bot.choose = slow_choose
        task = asyncio.create_task(client.run_forever())
        for _ in range(200):
            await asyncio.sleep(0.05)
            if len(received) >= 99 or any(r.get("done") for r in received):
                break
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, Exception):
            pass
    return received


async def recv_action(ws, received, timeout=3.0):
    msg = json.loads(await asyncio.wait_for(ws.recv(), timeout))
    received.append(msg)
    return msg


def test_normal_turn_gets_legal_action(tmp_path):
    async def script(ws, received):
        await ws.send(json.dumps(state()))
        msg = await recv_action(ws, received)
        assert msg["type"] == "action" and msg["action"] in ("fold", "call", "raise")
        if msg["action"] == "raise":
            assert isinstance(msg["amount"], int) and msg["amount"] >= 40
        received.append({"done": True})
    received = asyncio.run(run_scenario(tmp_path, script))
    assert received[0] == {"type": "join", "player_id": "me", "name": "me"}
    assert any(r.get("type") == "action" for r in received)


def test_slow_decision_sends_safe_action_within_budget(tmp_path):
    async def script(ws, received):
        start = time.perf_counter()
        await ws.send(json.dumps(state()))           # facing a bet: safe action is fold
        msg = await recv_action(ws, received)
        elapsed = time.perf_counter() - start
        assert msg["action"] == "fold"
        assert elapsed < 1.5                         # budget 0.5 s, far below the server's 5 s
        received.append({"done": True})
    asyncio.run(run_scenario(tmp_path, script, budget=0.5, slow=2.0))


def test_rejected_action_is_followed_by_safe_action(tmp_path):
    async def script(ws, received):
        await ws.send(json.dumps(state(current_bet=20, my_bet=20)))   # free to check
        first = await recv_action(ws, received)
        await ws.send(json.dumps({"type": "action_result", "payload": {"ok": False, "error": "test rejection"}}))
        second = await recv_action(ws, received)
        assert second == {"type": "action", "action": "check"}
        received.append({"done": True, "first": first})
    asyncio.run(run_scenario(tmp_path, script))


def test_garbage_and_errors_do_not_kill_the_client(tmp_path):
    async def script(ws, received):
        await ws.send("not json at all")
        await ws.send(json.dumps({"type": "error", "message": "Join the table first"}))
        await ws.send(json.dumps({"type": "state", "payload": {"phase": "WAITING", "players": []}}))
        await ws.send(json.dumps({"weird": True}))
        await ws.send(json.dumps(state()))
        msg = await recv_action(ws, received)
        assert msg["type"] == "action"
        received.append({"done": True})
    asyncio.run(run_scenario(tmp_path, script))


def test_reconnects_after_server_closes(tmp_path):
    connections = []

    async def script(ws, received):
        connections.append(1)
        if len(connections) == 1:
            await ws.close()                         # drop the first connection
            return
        await ws.send(json.dumps(state()))
        await recv_action(ws, received)
        received.append({"done": True})
    received = asyncio.run(run_scenario(tmp_path, script))
    assert len(connections) >= 2
    assert sum(1 for r in received if r.get("type") == "join") >= 2


def test_poisoned_messages_never_close_the_socket(tmp_path):
    async def script(ws, received):
        await ws.send(json.dumps([1, 2, 3]))                                   # not an object
        await ws.send(json.dumps({"type": "state", "payload": {"current_turn": "me", "players": [{"id": "me"}]}}))
        await ws.send(json.dumps({"type": "action_result", "payload": None}))
        await ws.send(json.dumps({"type": "state", "payload": "garbage"}))
        await ws.send(json.dumps(state()))                                     # a real turn afterwards
        msg = await recv_action(ws, received)
        assert msg["type"] == "action"
        received.append({"done": True})
    connections = []

    async def counting(ws, received):
        connections.append(1)
        await script(ws, received)
    asyncio.run(run_scenario(tmp_path, counting))
    assert len(connections) == 1          # the same socket survived every bad message
