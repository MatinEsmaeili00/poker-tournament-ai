"""
Run the Apex bot against the official server.

    python -m apex --player-id group-7 --url ws://SERVER_HOST:8000/ws
    python -m apex --player-id group-7 --name "Group 7" --budget 3.0 --models models/opponents.json -v
"""

import argparse
import asyncio
import logging

from .client import Client
from .final import load_final_config


def main(argv=None):
    ap = argparse.ArgumentParser(description="Apex tournament poker bot")
    ap.add_argument("--player-id", required=True)
    ap.add_argument("--url", default="ws://localhost:8000/ws")
    ap.add_argument("--name")
    ap.add_argument("--budget", type=float, default=3.0, help="hard per-turn budget (s); server limit is 5")
    ap.add_argument("--samples", type=int, default=None)
    ap.add_argument("--models", default="models/opponents.json", help="opponent models (persisted)")
    ap.add_argument("--logs", default="logs")
    ap.add_argument("--config", help="bot configuration JSON (default: models/final_config.json)")
    ap.add_argument("--chip-ev", action="store_true", help="disable the tournament utility")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = load_final_config(args.config)
    if args.samples:
        cfg.samples = args.samples
    if args.chip_ev:
        cfg.tournament = False
    client = Client(args.player_id, args.url, name=args.name, config=cfg, budget_s=args.budget,
                    log_dir=args.logs, models_path=args.models, verbose=args.verbose)
    try:
        asyncio.run(client.run_forever())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
