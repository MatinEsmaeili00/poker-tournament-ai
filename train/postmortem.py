"""
Post-game review: why did we win or lose this game? Works on every recorded game, live
(logs/<ID>-<time>.jsonl, written by the client) or arena (--record-dir, .jsonl.gz).

    python -m train.postmortem logs/MYID-20261203-140000.jsonl              # every game in the log
    python -m train.postmortem logs/MYID-*.jsonl --last                      # only the latest game
    python -m train.postmortem logs/MYID-20261203-140000.jsonl --game 2     # only the 2nd game of that log
    python -m train.postmortem logs/MYID-*.jsonl --out logs/reviews/        # one .md per game

The live client runs it by itself after every game (logs/reviews/). For each game:
  * the result (place, chips, won or lost) and the opponents;
  * where our chips went: hands won/lost at showdown, hands we folded (preflop / after the
    flop), pots taken without a showdown;
  * per opponent: net chips between us, how often we folded to his bets, his style, and the
    BLUFFS HE SHOWED: hands he bet or raised with and that were weak at showdown (they beat
    less than half of random hands on that board);
  * our biggest losing hands, with the actions.
Only information the server sent to us is used (hole cards of others only when shown).
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from apex.cards import from_server
from apex.state import read_table
from apex.tracker import Tracker
from train.replay import guess_me, iter_states

RANK = "23456789TJQKA"
SUIT = {"hearts": "h", "diamonds": "d", "clubs": "c", "spades": "s"}


def show(cards):
    out = []
    for c in cards or []:
        if c.get("rank") in (None, "?"):
            continue
        out.append(RANK[int(c["rank"]) - 2] + SUIT.get(c.get("suit"), "?"))
    return " ".join(out) or "-"


def strength_vs_random(hole, board):
    """Share of random hands this hand beats (ties half) by the river; None if unknown."""
    try:
        import apex_core
        h = [from_server(c) for c in hole]
        b = [from_server(c) for c in board]
        if None in h or None in b or len(h) != 2 or len(b) in (1, 2):
            return None
        from apex.cards import live_mask
        w = live_mask(h + b).astype(np.float32)[None, :]
        my, opp, _ = apex_core.simulate(h, b, w, 600, 12345, 1)
        my, opp = my.astype(np.int64), opp[:, 0].astype(np.int64)
        return float(np.where(my > opp, 1.0, np.where(my == opp, 0.5, 0.0)).mean())
    except Exception:
        return None


def iter_records(path):
    """(kind, payload) for states and our sent actions, in order."""
    import gzip
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as f:
        for line in f:
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind = rec.get("type")
            if kind in ("state", "sent", "meta"):
                yield kind, rec.get("payload", rec)


def split_games(path):
    """Yield (me, [records]) per game: a game runs from hand 1 to match_complete (or the next reset)."""
    me, game, last_done = None, [], None
    for kind, rec in iter_records(path):
        if kind == "meta":
            me = rec.get("player_id") or me
            continue
        if kind == "state":
            if me is None:
                me = guess_me(path, rec)
            done = rec.get("hands_completed", 0)
            if last_done is not None and done < last_done and any(r[0] == "state" and r[1].get("hand_number", 0) > 0
                                                                  for r in game):
                yield me, game
                game = []
            last_done = done
            if rec.get("hand_number", 0) == 0 and not game:
                continue
            game.append((kind, rec))
            if rec.get("match_complete"):
                yield me, game
                game, last_done = [], None
        elif game:
            game.append((kind, rec))
    if any(r[0] == "state" and r[1].get("hand_number", 0) > 0 for r in game):
        yield me, game


def review_game(me, records):
    hands = {}                     # hand number -> info
    tracker = Tracker(me, {})
    logs = {}
    original_close = tracker._close_hand

    def close(hand, table, terminal, same_match):
        logs[hand.key[1]] = list(hand.log)
        return original_close(hand, table, terminal, same_match)
    tracker._close_hand = close
    last_state = None
    names = {}
    for kind, rec in records:
        if kind == "sent":
            if last_state is not None:
                h = hands.get(last_state.get("hand_number"))
                if h is not None:
                    seat = next((p for p in last_state["players"] if p["id"] == me), None)
                    to_call = max(last_state.get("current_bet", 0) - (seat or {}).get("bet", 0), 0)
                    h["ours"].append((last_state.get("phase"), rec.get("action"), rec.get("amount", 0), to_call,
                                      last_state.get("pot", 0), (rec.get("info") or {}).get("eq")))
            continue
        state = rec
        try:
            tracker.observe(read_table(state))
        except Exception:
            pass
        last_state = state
        n = state.get("hand_number", 0)
        if n <= 0:
            continue
        for p in state["players"]:
            names[p["id"]] = p.get("name", p["id"])
        h = hands.get(n)
        if h is None:
            h = hands[n] = {"start_pl": {p["id"]: p.get("profit_loss", 0) for p in state["players"]},
                            "ours": [], "showdown": None, "board": [], "hole": None, "folded": False}
        me_seat = next((p for p in state["players"] if p["id"] == me), None)
        if me_seat:
            if any(c.get("rank") not in (None, "?") for c in me_seat.get("hole_cards", [])):
                h["hole"] = me_seat["hole_cards"]
            h["folded"] = me_seat.get("folded", False)
        if state.get("community_cards"):
            h["board"] = state["community_cards"]
        if state.get("phase") == "SHOWDOWN":
            h["showdown"] = {p["id"]: p["hole_cards"] for p in state["players"]
                             if p["id"] != me and any(c.get("rank") not in (None, "?") for c in p.get("hole_cards", []))}
        h["end_pl"] = {p["id"]: p.get("profit_loss", 0) for p in state["players"]}
    if last_state is not None:
        try:
            tracker.observe(read_table({**last_state, "hand_number": last_state.get("hand_number", 0) + 1,
                                        "phase": "WAITING"}))
        except Exception:
            pass
    final = last_state
    return summarize(me, hands, logs, final, names, tracker)


def summarize(me, hands, logs, final, names, tracker):
    players = final["players"]
    stacks = {p["id"]: p["stack"] for p in players}
    order = sorted(stacks, key=lambda pid: -stacks[pid])
    place = 1 + sum(1 for pid in stacks if stacks[pid] > stacks.get(me, 0)) if me in stacks else None
    best = max(stacks.values())
    won = stacks.get(me) == best
    busted = stacks.get(me, 0) == 0
    where = "busted" if busted else f"place {place} of {len(players)}"
    lines = [f"# Game review: {names.get(me, me)} {'WON' if won else 'lost'} "
             f"({where}, {stacks.get(me, 0)} chips, {final.get('hands_completed', 0)} hands)", ""]
    lines += ["| place | player | chips |", "|---:|---|---:|"]
    for pid in order:
        rank = 1 + sum(1 for q in stacks if stacks[q] > stacks[pid])
        lines.append(f"| {rank if stacks[pid] > 0 else 'busted'} | {names.get(pid, pid)}{' (us)' if pid == me else ''} "
                     f"| {stacks[pid]} |")
    lines.append("")

    buckets = defaultdict(lambda: [0, 0])
    vs = defaultdict(float)
    faced = defaultdict(lambda: [0, 0])          # bettor -> [our folds, decisions facing his bet]
    bluffs = defaultdict(list)
    value = defaultdict(int)
    losses = []
    for n, h in sorted(hands.items()):
        if h["hole"] is None:                    # not dealt in (busted, or joined late)
            continue
        end = h.get("end_pl", h["start_pl"])
        delta = {pid: end.get(pid, 0) - h["start_pl"].get(pid, 0) for pid in end}
        d = delta.get(me, 0)
        streets = [o[0] for o in h["ours"]]
        if h["showdown"] is not None and not h["folded"]:
            key = "won at showdown" if d > 0 else ("lost at showdown" if d < 0 else "split at showdown")
        elif h["folded"]:
            key = "we folded preflop" if not any(s != "PREFLOP" for s in streets) else "we folded after the flop"
        elif d > 0:
            key = "won without showdown (they folded)"
        else:
            key = "other (blinds, no action)"
        buckets[key][0] += d
        buckets[key][1] += 1
        others = {pid: x for pid, x in delta.items() if pid != me}
        if d < 0:
            gain = {pid: x for pid, x in others.items() if x > 0}
            tot = sum(gain.values())
            for pid, x in gain.items():
                vs[pid] += d * x / tot
        elif d > 0:
            loss = {pid: -x for pid, x in others.items() if x < 0}
            tot = sum(loss.values())
            for pid, x in loss.items():
                vs[pid] += d * x / tot
        log = logs.get(n, [])
        bettors = [pid for street, pid, action, _ in log if action == "raise"]
        for street, action, amount, to_call, pot, eq in h["ours"]:
            if to_call > 0 and street != "PREFLOP":
                last = [pid for s, pid, a, _ in log if a == "raise" and s == street]
                if last:
                    faced[last[-1]][1] += 1
                    faced[last[-1]][0] += action == "fold"
        if h["showdown"]:
            for pid, hole in h["showdown"].items():
                if pid not in bettors:
                    continue
                s = strength_vs_random(hole, h["board"])
                if s is None:
                    continue
                if s < 0.5:
                    bluffs[pid].append((n, show(hole), show(h["board"]), s))
                else:
                    value[pid] += 1
        if d < 0:
            losses.append((d, n, h, log))

    lines += ["## Where our chips went", "", "| hands | count | chips |", "|---|---:|---:|"]
    for key, (chips, count) in sorted(buckets.items(), key=lambda kv: kv[1][0]):
        lines.append(f"| {key} | {count} | {chips:+d} |")
    lines.append("")

    lines += ["## Opponents", "",
              "| opponent | chips we won (+) / lost (-) to him | style | we folded to his bets | "
              "bets he showed down: bluffs / value |", "|---|---:|---|---:|---:|"]
    from apex.adaptive import opponent_features
    from train.review import style
    for pid in order:
        if pid == me:
            continue
        model = tracker.models.get(pid)
        st = style(opponent_features(model)) if model is not None and model.hands >= 10 else "few hands"
        f, t = faced.get(pid, [0, 0])
        lines.append(f"| {names.get(pid, pid)} | {vs.get(pid, 0):+.0f} | {st} | "
                     f"{f}/{t}{f' ({100 * f / t:.0f}%)' if t else ''} | {len(bluffs.get(pid, []))} / {value.get(pid, 0)} |")
    lines.append("")
    shown = [(pid, b) for pid, bl in bluffs.items() for b in bl]
    if shown:
        lines += ["Bluffs shown at showdown (he bet or raised in the hand; his hand beat < 50% of random hands):", ""]
        for pid, (n, hole, board, s) in shown[:12]:
            lines.append(f"- hand {n}: {names.get(pid, pid)} showed {hole} on {board} ({100 * s:.0f}%)")
        lines.append("")
    faced_total = [sum(v[0] for v in faced.values()), sum(v[1] for v in faced.values())]
    if faced_total[1]:
        lines.append(f"We folded to {faced_total[0]} of {faced_total[1]} bets after the flop "
                     f"({100 * faced_total[0] / faced_total[1]:.0f}%).")
        lines.append("")

    losses.sort(key=lambda x: x[0])
    if losses:
        lines += ["## Biggest losing hands", ""]
        for d, n, h, log in losses[:5]:
            ours = ", ".join(f"{s.lower()} {a}{' ' + str(amt) if a == 'raise' else ''}"
                             + (f" (eq {eq:.2f})" if isinstance(eq, (int, float)) else "")
                             for s, a, amt, _, _, eq in h["ours"])
            theirs = ", ".join(f"{s.lower()} {names.get(pid, pid)} {a}" for s, pid, a, _ in log if a != "check")
            sd = "; ".join(f"{names.get(pid, pid)} showed {show(c)}" for pid, c in (h["showdown"] or {}).items())
            lines.append(f"- hand {n}: {d:+d} chips. Us {show(h['hole'])}, board {show(h['board'])}. "
                         f"We: {ours or '-'}. They: {theirs or '-'}.{' ' + sd if sd else ''}")
        lines.append("")
    return {"won": won, "place": place, "busted": busted, "stack": stacks.get(me), "hands": final.get("hands_completed", 0),
            "players": {names.get(pid, pid): stacks[pid] for pid in order}, "text": "\n".join(lines) + "\n"}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--last", action="store_true", help="only the latest game")
    ap.add_argument("--game", type=int, help="only the N-th game of each log (1 = first)")
    ap.add_argument("--out", help="folder: write one .md per game there")
    a = ap.parse_args(argv)
    games = []
    for path in sorted(a.paths):
        for i, (me, records) in enumerate(split_games(path)):
            if a.game is None or i + 1 == a.game:
                games.append((path, i, me, records))
    if a.last:
        games = games[-1:]
    for path, i, me, records in games:
        if me is None:
            continue
        r = review_game(me, records)
        if a.out:
            out = Path(a.out)
            out.mkdir(parents=True, exist_ok=True)
            target = out / f"{Path(path).name.split('.')[0]}-game{i + 1}.md"
            target.write_text(r["text"])
            print(f"{target}: {'won' if r['won'] else 'lost'}, place {r['place']}, {r['stack']} chips")
        else:
            print(f"<!-- {path} game {i + 1} -->")
            print(r["text"])


if __name__ == "__main__":
    main()
