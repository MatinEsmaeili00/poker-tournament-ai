"""
End-to-end test on the REAL official server (unchanged), over real WebSockets.

1. starts `uvicorn app.server:app` from ./official/ai-poker-server on a free port
   (optionally with a temporary config.toml copy for non-default settings — the official
   file is never edited; the server reads config.toml from its own directory, so a
   non-default run uses a scratch copy of the server tree)
2. starts our client (python -m apex) and opponent bots (python -m live.ws_bot) as
   separate processes
3. connects as an instructor observer, presses Start (resume = continuous play), waits for
   the match to finish, restarts it N times
4. reports per match: final stacks, winner, our decisions, server timeouts per player,
   and our client's own latency/rejection statistics (from its JSONL log)

    python -m live.run_live_match --opponents nit,maniac,calling_station,mirror,v2 --matches 3
"""

import argparse
import asyncio
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import websockets

ROOT = Path(__file__).resolve().parent.parent
OFFICIAL = ROOT / "official" / "ai-poker-server"
PY = sys.executable


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server(port, config=None):
    cwd = OFFICIAL
    if config:
        tmp = Path(tempfile.mkdtemp(prefix="poker-server-"))
        shutil.copytree(OFFICIAL / "app", tmp / "app")
        shutil.copytree(OFFICIAL / "frontend", tmp / "frontend")
        (tmp / "config.toml").write_text("".join(f"{k} = {v}\n" for k, v in config.items()))
        cwd = tmp
    proc = subprocess.Popen([PY, "-m", "uvicorn", "app.server:app", "--host", "127.0.0.1", "--port", str(port),
                             "--log-level", "warning"], cwd=cwd)
    for _ in range(100):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return proc
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("server did not start")


async def observe_matches(url, n_players, matches, timeout_s):
    results = []
    async with websockets.connect(url) as ws:
        await ws.send(json.dumps({"type": "observe"}))
        state, timeouts, started = None, {}, False
        deadline = time.time() + timeout_s
        while len(results) < matches and time.time() < deadline:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
            except asyncio.TimeoutError:
                raw = None
            if raw:
                msg = json.loads(raw)
                if msg.get("type") != "state":
                    continue
                state = msg["payload"]
                last = state.get("last_action") or {}
                if "timeout" in last:
                    pid = last["timeout"]["player"]
                    timeouts[pid] = timeouts.get(pid, 0) + 1
            if state is None:
                continue
            if not started and len(state["players"]) >= n_players and state["phase"] == "WAITING" \
                    and not state["match_complete"]:
                await ws.send(json.dumps({"type": "resume"}))
                started = True
            if started and state["match_complete"] and state["phase"] == "WAITING":
                results.append({"hands": state["hands_completed"],
                                "stacks": {p["id"]: p["stack"] for p in state["players"]},
                                "timeouts": dict(timeouts)})
                print(f"match {len(results)}: {results[-1]}", flush=True)
                timeouts, started = {}, False
                if len(results) < matches:
                    await ws.send(json.dumps({"type": "restart_match"}))
                    state = None
    return results


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--opponents", default="nit,maniac,calling_station,mirror,v2")
    ap.add_argument("--matches", type=int, default=2)
    ap.add_argument("--hero-args", default="", help="extra args for python -m apex")
    ap.add_argument("--timeout", type=float, default=1800)
    ap.add_argument("--config", help="JSON dict of server settings (scratch copy of the server)")
    a = ap.parse_args(argv)
    port = free_port()
    url = f"ws://127.0.0.1:{port}/ws"
    server = start_server(port, json.loads(a.config) if a.config else None)
    procs = []
    logs = ROOT / "results" / "raw" / "live" / time.strftime("%Y%m%d-%H%M%S")
    logs.mkdir(parents=True, exist_ok=True)
    try:
        procs.append(subprocess.Popen([PY, "-m", "apex", "--player-id", "apex-hero", "--url", url, "--logs", str(logs),
                                       "--models", str(logs / "models.json")] + a.hero_args.split(), cwd=ROOT))
        for i, strategy in enumerate(a.opponents.split(",")):
            procs.append(subprocess.Popen([PY, "-m", "live.ws_bot", "--strategy", strategy,
                                           "--player-id", f"opp{i + 1}-{strategy}", "--url", url, "--seed", str(i)],
                                          cwd=ROOT))
        results = asyncio.run(observe_matches(url, 1 + len(a.opponents.split(",")), a.matches, a.timeout))
        time.sleep(2.0)            # let the clients finish handling the last state (game records)
    finally:
        for p in procs:
            p.terminate()
        server.terminate()
        for p in procs + [server]:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()

    sent, rejected, late = [], 0, 0
    for f in logs.glob("apex-hero-2*.jsonl"):          # the client's message logs (not games-*.jsonl)
        for line in f.read_text().splitlines():
            rec = json.loads(line)
            if rec["type"] == "sent":
                sent.append(rec["payload"]["ms"])
            elif rec["type"] == "action_result" and rec["payload"] and not rec["payload"].get("ok"):
                rejected += 1
    wins = sum(1 for r in results if max(r["stacks"].values()) == r["stacks"].get("apex-hero", -1))
    hero_timeouts = sum(r["timeouts"].get("apex-hero", 0) for r in results)
    sent.sort()
    print(json.dumps({
        "matches": len(results), "apex_wins": wins, "apex_decisions": len(sent),
        "apex_latency_ms": {"mean": round(sum(sent) / max(len(sent), 1), 2),
                            "p99": sent[int(0.99 * (len(sent) - 1))] if sent else None, "max": sent[-1] if sent else None},
        "apex_rejected": rejected, "apex_server_timeouts": hero_timeouts, "log_dir": str(logs),
        "games_recorded": len((logs / "games-apex-hero.jsonl").read_text().splitlines())
        if (logs / "games-apex-hero.jsonl").exists() else 0,
    }, indent=1))


if __name__ == "__main__":
    main()
