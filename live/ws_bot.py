"""
Run any arena bot (legacy or generated) as a real WebSocket client, like a student bot.

The loop mirrors scripts/student_bot.py from the official repo: act only on a new turn
signature, never twice for the same turn, feed every state message to the bot if it wants
broadcasts.

    python -m live.ws_bot --strategy nit --player-id opp-1 --url ws://localhost:8000/ws
"""

import argparse
import asyncio
import json

import websockets

from arena.registry import make_bot


def turn_signature(state):
    return (state["hand_number"], state["phase"], state["current_bet"],
            tuple((p["id"], p["bet"], p["folded"], p["all_in"]) for p in state["players"]))


async def run(strategy, player_id, url, seed=0):
    bot = make_bot(strategy, player_id, seed=seed)
    async with websockets.connect(url, ping_interval=20, ping_timeout=60) as ws:
        await ws.send(json.dumps({"type": "join", "player_id": player_id, "name": player_id}))
        pending, last_turn = False, None
        async for raw in ws:
            message = json.loads(raw)
            if message["type"] in ("error", "action_result"):
                pending = False
                continue
            if message["type"] != "state":
                continue
            state = message["payload"]
            if state["hand_number"] == 0:
                pending, last_turn = False, None
            if bot.wants_broadcasts:
                try:
                    bot.observe(state)
                except Exception:
                    pass
            if pending or state["current_turn"] != player_id:
                continue
            turn = turn_signature(state)
            if turn == last_turn:
                continue
            try:
                action, amount = await asyncio.get_running_loop().run_in_executor(None, bot.decide, state)
            except Exception:
                me = next(p for p in state["players"] if p["id"] == player_id)
                action, amount = ("check", 0) if me["bet"] == state["current_bet"] else ("fold", 0)
            out = {"type": "action", "action": action}
            if action == "raise":
                out["amount"] = int(amount)
            await ws.send(json.dumps(out))
            pending, last_turn = True, turn


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategy", required=True)
    ap.add_argument("--player-id", required=True)
    ap.add_argument("--url", default="ws://localhost:8000/ws")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    asyncio.run(run(a.strategy, a.player_id, a.url, a.seed))


if __name__ == "__main__":
    main()
