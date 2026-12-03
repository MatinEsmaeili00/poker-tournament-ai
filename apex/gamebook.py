"""
Game book: one record per finished game, written by the live client to logs/games-<ID>.jsonl,
and an automatic post-game review (train/postmortem.py) in logs/reviews/.

Every message is already in the client's JSONL log; the game book adds the per-game summary
(players, final chips, our place, won or lost) and what the bot learned about each opponent
at the end of the game (style, how often he bets, how much his bets are trusted).
"""

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class GameBook:
    def __init__(self, player_id, log_dir, log_path):
        self.player_id = player_id
        self.log_dir = Path(log_dir)
        self.log_path = Path(log_path)
        self.path = self.log_dir / f"games-{player_id}.jsonl"
        self.games = 0
        self.closed = False
        self.last_done = None

    def observe(self, payload, bot):
        """Call with every state; returns the record when a game has just finished."""
        done = payload.get("hands_completed", 0)
        if self.last_done is not None and done < self.last_done:
            self.closed = False                      # Restart: a new game
        self.last_done = done
        if not payload.get("match_complete") or self.closed or payload.get("hand_number", 0) <= 0:
            return None
        self.closed = True
        self.games += 1
        record = self.record(payload, bot)
        with open(self.path, "a") as f:
            f.write(json.dumps(record) + "\n")
        self.review(self.games)
        return record

    def record(self, payload, bot):
        players = payload.get("players", [])
        stacks = {p["id"]: p.get("stack", 0) for p in players}
        mine = stacks.get(self.player_id, 0)
        best = max(stacks.values()) if stacks else 0
        reads = {}
        try:
            from train.review import style
            from .adaptive import opponent_features
            for p in players:
                pid = p["id"]
                if pid == self.player_id or pid not in bot.models:
                    continue
                m = bot.models[pid]
                feats = opponent_features(m)
                reads[pid] = {"name": p.get("name", pid), "hands": m.hands, "style": style(feats),
                              **{k: round(v, 3) for k, v in feats.items()},
                              "bluff_read_post": round(bet_noise(bot, m, "post"), 3),
                              "bluff_read_pf": round(bet_noise(bot, m, "pf"), 3)}
        except Exception as error:                 # the record must never break the client
            reads = {"error": repr(error)}
        return {
            "ended": time.strftime("%Y-%m-%d %H:%M:%S"), "log": str(self.log_path), "game_in_log": self.games,
            "hands": payload.get("hands_completed", 0),
            "players": {p.get("name", p["id"]): stacks[p["id"]] for p in players},
            "our_chips": mine, "place": 1 + sum(1 for s in stacks.values() if s > mine),
            "won": mine == best and mine > 0, "busted": mine == 0, "opponents": reads,
        }

    def review(self, game):
        """Write the post-game review in a separate low-priority process (never slows a decision).
        The game number is explicit: after Restart the log already holds the next game's start."""
        try:
            reviews = self.log_dir / "reviews"
            reviews.mkdir(parents=True, exist_ok=True)
            errors = open(reviews / "errors.log", "a")
            subprocess.Popen(["nice", "-n", "10", sys.executable, "-m", "train.postmortem", str(self.log_path),
                              "--game", str(game), "--out", str(reviews)],
                             cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=errors)
        except Exception:
            pass


def bet_noise(bot, model, group):
    """How little the bot trusts this opponent's bets/raises (0 = a bet means strength, 1 = random)."""
    cfg = bot.cfg
    situation = "post_open" if group == "post" else "pf_open"
    f = model.aggression_frequency(situation)
    if cfg.noise_map:
        from .opponents import map_noise
        value = map_noise(cfg.noise_map[group + "_raise"], f, model.vpip.mean)
        if cfg.learn_noise:                          # corrected by the bluffs/value he showed down
            from .opponents import beta_grid_prior
            value = model.noise(group + "_raise", beta_grid_prior(value, cfg.noise_strength))
        return value
    if cfg.learn_noise:
        return model.noise(group + "_raise")
    from .tracker import RAISE_NOISE
    return RAISE_NOISE
