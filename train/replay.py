"""
Replay recorded state messages through the Apex tracker to rebuild opponent models.

Accepted inputs (one JSON object per line, optionally .gz):
  * logs written by the live client (apex/client.py):   {"t":..., "type":"state", "payload":{...}}
  * logs written by the arena recorder (arena/recorder.py), same format
  * a bare state payload per line ({"phase":..., "players":[...], ...})
A line {"type":"meta","player_id":ID} names the recording bot; otherwise pass --me or the
file name prefix (client logs are named <player_id>-<time>.jsonl) is used.

    python -m train.replay logs/*.jsonl --out models/replayed.json
"""

import argparse
import gzip
import json
from pathlib import Path

from apex.opponents import OpponentModel
from apex.state import read_table
from apex.tracker import Tracker


def iter_states(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("type") == "meta":
                yield "meta", rec
            elif rec.get("type") == "state" and isinstance(rec.get("payload"), dict):
                yield "state", rec["payload"]
            elif "players" in rec and "phase" in rec:
                yield "state", rec


def guess_me(path, payload):
    name = Path(path).name.split("-")[0]
    ids = [p["id"] for p in payload.get("players", [])]
    for pid in ids:
        if Path(path).name.startswith(pid):
            return pid
    # the only seat whose hole cards are visible outside showdown is the recorder's
    if payload.get("phase") in ("PREFLOP", "FLOP", "TURN", "RIVER"):
        seen = [p["id"] for p in payload["players"] if any(c.get("rank") not in ("?", None) for c in p.get("hole_cards", []))]
        if len(seen) == 1:
            return seen[0]
    return name if name in ids else None


def replay_per_file(paths, me=None, priors=None):
    """One fresh model set per file (arena logs reuse seat ids for different bots)."""
    out = []
    for path in paths:
        out.extend(replay([path], me=me, priors=priors).values())
    return out


def replay(paths, me=None, models=None, priors=None):
    """Feed every file through a Tracker; returns {opponent id: OpponentModel}."""
    models = {} if models is None else models
    recorders = set()
    for path in paths:
        tracker, who = None, me
        for kind, rec in iter_states(path):
            if kind == "meta":
                who = rec.get("player_id") or who
                tracker = None
                continue
            if who is None:
                who = guess_me(path, rec)
                if who is None:
                    continue
            if tracker is None:
                tracker = Tracker(who, models, priors=priors)
                recorders.add(who)
            try:
                tracker.observe(read_table(rec))
            except Exception:
                continue
    for who in recorders:
        models.pop(who, None)
    return models


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--me")
    ap.add_argument("--out", default="models/replayed.json")
    a = ap.parse_args(argv)
    models = replay(a.paths, me=a.me)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({pid: m.to_dict() for pid, m in models.items()}))
    for m in models.values():
        print(m.summary())
    print(f"{len(models)} opponent models -> {out}")


if __name__ == "__main__":
    main()


__all__ = ["replay", "iter_states", "OpponentModel"]
