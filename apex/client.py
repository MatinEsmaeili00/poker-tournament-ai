"""
Live WebSocket client for the official server (protocol: server README / app/server.py).

Design goals, in order:
1. Never lose the seat. On the official server a dropped socket DELETES the player and its
   chips, and rejoining mid-match is refused. So: no unhandled exception anywhere, the
   decision runs in a worker thread (the event loop keeps answering WebSocket pings), and
   nothing we send can make the server close the socket.
2. Always act in time. Each turn has a hard budget (default 3.0 s of the 5 s limit). If the
   decision is late, a safe action is sent (check if free, otherwise fold).
3. Never waste a turn. A rejected action is followed at once by a safe action instead of
   waiting for the server's 5 s timer.
4. Remember. Every message is appended to a JSONL log (the "recorded match data" format used
   by train/replay.py), opponent models are saved after every hand so a restart of this
   process keeps what was learned, and every finished game gets a record in
   logs/games-<ID>.jsonl plus a post-game review in logs/reviews/ (apex/gamebook.py).
"""

import asyncio
import json
import logging
import time
from pathlib import Path

import websockets

from .bot import ApexBot, Config, safe_action
from .opponents import OpponentModel
from .state import read_table

log = logging.getLogger("apex.client")


def turn_signature(payload):
    return (payload.get("hand_number"), payload.get("phase"), payload.get("current_bet"),
            tuple((p["id"], p.get("bet"), p.get("folded"), p.get("all_in")) for p in payload.get("players", [])))


class Client:
    def __init__(self, player_id, url, name=None, config=None, budget_s=3.0, log_dir="logs",
                 models_path=None, verbose=False):
        self.player_id = player_id
        self.url = url
        self.name = (name or player_id)[:24]
        self.budget_s = budget_s
        self.verbose = verbose
        self.models_path = Path(models_path) if models_path else None
        models = self._load_models()
        self.bot = ApexBot(player_id, config=config or Config(), models=models)
        self._load_results()
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        self.log_path = self.log_dir / f"{player_id}-{stamp}.jsonl"
        self.log_file = open(self.log_path, "a", buffering=1)
        from .gamebook import GameBook
        self.gamebook = GameBook(player_id, self.log_dir, self.log_path)
        self.last_turn = None
        self.pending = False
        self.last_payload = None
        self.last_hand_saved = None
        self.stats = {"decisions": 0, "late": 0, "rejected": 0, "max_ms": 0.0}

    # ----------------------------------------------------------------- persistence
    def _load_models(self):
        if not self.models_path or not self.models_path.exists():
            return {}
        try:
            data = json.loads(self.models_path.read_text())
            return {pid: OpponentModel.from_dict(d) for pid, d in data.items()}
        except Exception as error:
            log.warning("could not load models: %r", error)
            return {}

    def _results_path(self):
        return self.models_path.with_name(self.models_path.stem + ".results.json") if self.models_path else None

    def _load_results(self):
        """Our own results per table from earlier matches (E15 results memory)."""
        path = self._results_path()
        if not path or not path.exists():
            return
        try:
            from .adaptive import ResultsMemory
            self.bot.results = ResultsMemory(json.loads(path.read_text()))
        except Exception as error:
            log.warning("could not load results memory: %r", error)

    def _save_models(self):
        if not self.models_path:
            return
        try:
            tmp = self.models_path.with_suffix(".tmp")
            tmp.write_text(json.dumps({pid: m.to_dict() for pid, m in self.bot.models.items()}))
            tmp.replace(self.models_path)
            # finished matches only: the match in progress is public in every state
            # (profit_loss, hands_played), so a restarted client recovers it from the server
            path = self._results_path()
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.bot.results.to_dict()))
            tmp.replace(path)
        except Exception as error:
            log.warning("could not save models: %r", error)

    def _record(self, kind, payload):
        try:
            self.log_file.write(json.dumps({"t": time.time(), "type": kind, "payload": payload}) + "\n")
        except Exception:
            pass

    # ----------------------------------------------------------------- main loop
    async def run_forever(self):
        """Connect, join, play. Reconnect with backoff if the connection drops."""
        backoff = 0.5
        while True:
            try:
                async with websockets.connect(self.url, ping_interval=20, ping_timeout=60,
                                              close_timeout=5, max_size=2 ** 22) as ws:
                    backoff = 0.5
                    await self._join(ws)
                    await self._loop(ws)
            except (OSError, websockets.exceptions.WebSocketException) as error:
                log.warning("connection problem: %r; reconnecting in %.1fs", error, backoff)
            except asyncio.CancelledError:
                raise
            except Exception as error:               # never die
                log.exception("unexpected error: %r", error)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 5.0)

    async def _join(self, ws):
        await ws.send(json.dumps({"type": "join", "player_id": self.player_id, "name": self.name}))
        log.info("joined as %s", self.player_id)

    async def _loop(self, ws):
        async for raw in ws:
            # A bug while handling one message must never close the socket: leaving this
            # loop exits `async with websockets.connect`, which disconnects us, and the server
            # then deletes our seat and chips. So every message is handled in isolation.
            try:
                await self._handle(ws, raw)
            except (websockets.exceptions.ConnectionClosed, asyncio.CancelledError):
                raise
            except Exception as error:
                self.stats["handler_errors"] = self.stats.get("handler_errors", 0) + 1
                log.exception("error while handling a message (connection kept): %r", error)

    async def _handle(self, ws, raw):
        try:
            message = json.loads(raw)
        except Exception:
            return
        if not isinstance(message, dict):
            return
        kind = message.get("type")
        self._record(kind, message.get("payload", message.get("message")))
        if kind == "error":
            text = str(message.get("message", ""))
            log.info("server error: %s", text)
            self.pending = False
            if "Match already started" in text or "Table is full" in text:
                await asyncio.sleep(3.0)          # wait for the next lobby, then try again
                await self._join(ws)
        elif kind == "action_result":
            payload = message.get("payload") or {}
            self.pending = False
            if not payload.get("ok"):
                self.stats["rejected"] += 1
                log.warning("action rejected: %s", payload.get("error"))
                await self._send_safe(ws)
        elif kind == "state":
            await self._on_state(ws, message.get("payload") or {})

    async def _send_safe(self, ws):
        """After a rejection: check if free, otherwise fold (always legal)."""
        try:
            table = self.bot.observe(self.last_payload)
            if table.current_turn != self.player_id:
                return
            action, amount = safe_action(table, self.player_id)
            await ws.send(json.dumps({"type": "action", "action": action}))
            self.bot.commit(table, action, amount)
            self.pending = True
        except Exception as error:
            log.warning("safe action failed: %r", error)

    async def _on_state(self, ws, payload):
        self.last_payload = payload
        try:
            table = self.bot.observe(payload)
        except Exception as error:
            log.warning("observe failed: %r", error)
            table = read_table(payload)
        try:
            game = self.gamebook.observe(payload, self.bot)
            if game is not None:
                self._save_models()
                log.info("game %d finished: %s with %d chips (place %d) -> %s, review in %s/reviews/",
                         self.gamebook.games, "WON" if game["won"] else "lost", game["our_chips"], game["place"],
                         self.gamebook.path, self.log_dir)
        except Exception as error:
            log.warning("game book failed: %r", error)
        if table.hand_number != self.last_hand_saved and table.phase == "WAITING":
            self.last_hand_saved = table.hand_number
            self._save_models()
        if table.hand_number == 0:
            self.last_turn, self.pending = None, False
        if table.current_turn != self.player_id:
            self.pending = False
            return
        sig = turn_signature(payload)
        if self.pending or sig == self.last_turn:
            return
        self.last_turn = sig
        start = time.perf_counter()
        loop = asyncio.get_running_loop()
        try:
            action, amount = await asyncio.wait_for(loop.run_in_executor(None, self.bot.choose, table),
                                                    timeout=self.budget_s)
        except asyncio.TimeoutError:
            self.stats["late"] += 1
            action, amount = safe_action(table, self.player_id)
            log.warning("decision late; sending %s", action)
        except Exception as error:
            action, amount = safe_action(table, self.player_id)
            log.warning("decision failed: %r", error)
        message = {"type": "action", "action": action}
        if action == "raise":
            message["amount"] = int(amount)
        await ws.send(json.dumps(message))
        self.pending = True
        self.bot.commit(table, action, amount)
        ms = (time.perf_counter() - start) * 1000
        self.stats["decisions"] += 1
        self.stats["max_ms"] = max(self.stats["max_ms"], ms)
        self._record("sent", {**message, "ms": round(ms, 2), "info": _jsonable(self.bot.last_info)})
        if self.verbose:
            log.info("H%s %s -> %s %s (%.1f ms) %s", table.hand_number, table.phase, action,
                     amount if action == "raise" else "", ms, self.bot.last_info)


def _jsonable(d):
    out = {}
    for k, v in (d or {}).items():
        try:
            json.dumps(v)
            out[k] = v
        except TypeError:
            out[k] = repr(v)
    return out
