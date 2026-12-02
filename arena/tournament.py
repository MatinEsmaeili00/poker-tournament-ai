"""
Parallel tournament benchmark on the official engine.

Modes
  --hero H --field a,b,c,d,e     fixed opponents; H rotates through every seat
  --hero H --pool a,b,c,...      5 opponents drawn at random from the pool each match
  --royale a,b,c,...             every match seats 6 bots drawn from the list; all are scored

Examples
  python -m arena.tournament --hero rangeev --field calling_station,maniac,nit,random_bot,mirror --matches 600
  python -m arena.tournament --royale v1,v2,rangeev,nit,mirror,maniac,calling_station --matches 2000

Metrics per strategy: tournament win rate (share of matches finished with the most chips,
ties split) with a 95% confidence interval, mean final chips, bust rate, mean finishing rank,
bb/100, decision latency (mean / p50 / p99 / max), illegal actions, timeouts, errors.
"""

import argparse
import json
import math
import multiprocessing as mp
import os
import random
import sys
import time
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

from .match import MatchConfig, MatchRunner
from .registry import make_bot

ROOT = Path(__file__).resolve().parent.parent


RECORD_DIR = None


def _job(args):
    lineup, seed, cfg_dict, series, hero_seat = args
    random.seed(seed * 7919 + 17)          # legacy bots sample with the global RNG
    bots = [make_bot(name, f"S{i}", seed=seed * 101 + i) for i, name in enumerate(lineup)]
    if RECORD_DIR and hero_seat is not None:
        from .recorder import Recorder
        bots[hero_seat] = Recorder(bots[hero_seat], Path(RECORD_DIR) / f"{seed}.jsonl.gz")
    runner = MatchRunner(bots, MatchConfig(**cfg_dict))
    out = []
    try:
        for m in range(series):
            result = runner.play(seed * 1000 + m)
            seats = [asdict(s) for s in result.seats]
            if hero_seat is not None:
                seats[hero_seat]["strategy"] += " (hero)"
            out.append({"seed": result.seed, "hands": result.hands, "stacks": result.stacks,
                        "hero_seat": hero_seat, "seats": seats})
    finally:
        for bot in bots:
            bot.close()
    return out


def build_jobs(args):
    rng = random.Random(args.seed)
    jobs = []
    n = args.players
    for i in range(args.matches // args.series):
        seed = args.seed * 1_000_003 + i
        hero_seat = None
        if args.royale:
            pool = args.royale.split(",")
            lineup = rng.sample(pool, n) if len(pool) >= n else [rng.choice(pool) for _ in range(n)]
        else:
            if args.field:
                field = args.field.split(",")
                opps = [field[k % len(field)] for k in range(n - 1)]
            else:
                pool = args.pool.split(",")
                opps = [rng.choice(pool) for _ in range(n - 1)]
            seat = i % n                       # hero rotates through every seat
            lineup = opps[:seat] + [args.hero] + opps[seat:]
            hero_seat = seat
        jobs.append((lineup, seed, vars(args.cfg), args.series, hero_seat))
    return jobs


def summarize(matches, big_blind, focus=None):
    agg = defaultdict(lambda: defaultdict(float))
    times = defaultdict(list)
    problems = defaultdict(lambda: defaultdict(int))
    for match in matches:
        for s in match["seats"]:
            a = agg[s["strategy"]]
            a["n"] += 1
            a["win"] += s["win_share"]
            a["win_sq"] += s["win_share"] ** 2
            a["chips"] += s["final_stack"]
            a["bust"] += s["busted"]
            a["rank"] += s["rank"]
            a["hands"] += s["hands_dealt"]
            a["net"] += s["net"]
            a["decisions"] += s["decisions"]
            a["illegal"] += s["illegal"]
            a["timeouts"] += s["timeouts"]
            a["errors"] += s["errors"]
            times[s["strategy"]].extend(s["times"])
            for k, v in s["problems"].items():
                problems[s["strategy"]][k] += v
    rows = []
    for name, a in agg.items():
        n = a["n"]
        win = a["win"] / n
        var = max(a["win_sq"] / n - win * win, 1e-12)
        ci = 1.96 * math.sqrt(var / n)
        t = sorted(times[name]) or [0.0]
        rows.append({
            "strategy": name, "matches": int(n), "win_rate": win, "win_ci95": ci,
            "mean_chips": a["chips"] / n, "bust_rate": a["bust"] / n, "mean_rank": a["rank"] / n,
            "bb_per_100": (a["net"] / big_blind) / max(a["hands"], 1) * 100,
            "decisions": int(a["decisions"]),
            "lat_mean_ms": 1000 * sum(t) / len(t), "lat_p50_ms": 1000 * t[len(t) // 2],
            "lat_p99_ms": 1000 * t[min(len(t) - 1, int(0.99 * len(t)))], "lat_max_ms": 1000 * t[-1],
            "illegal": int(a["illegal"]), "timeouts": int(a["timeouts"]), "errors": int(a["errors"]),
            "problems": dict(problems[name]),
        })
    rows.sort(key=lambda r: (r["strategy"] != focus, -r["win_rate"]))
    return rows


def format_table(rows):
    head = (f"| {'strategy':<16} | {'matches':>7} | {'win rate':>15} | {'chips':>6} | {'bust':>5} | {'rank':>4} "
            f"| {'bb/100':>7} | {'ms mean/p99/max':>19} | {'illegal':>7} | {'timeout':>7} | {'errors':>6} |")
    sep = "|" + "|".join("-" * (len(c)) for c in head.split("|")[1:-1]) + "|"
    lines = [head, sep]
    for r in rows:
        lat = f"{r['lat_mean_ms']:.1f}/{r['lat_p99_ms']:.0f}/{r['lat_max_ms']:.0f}"
        lines.append(
            f"| {r['strategy']:<16} | {r['matches']:>7} | {100 * r['win_rate']:>6.1f}% ± {100 * r['win_ci95']:>4.1f}% "
            f"| {r['mean_chips']:>6.0f} | {100 * r['bust_rate']:>4.0f}% | {r['mean_rank']:>4.2f} "
            f"| {r['bb_per_100']:>+7.1f} | {lat:>19} | {r['illegal']:>7} | {r['timeouts']:>7} | {r['errors']:>6} |")
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(description="Parallel tournament benchmark on the official engine")
    p.add_argument("--hero")
    p.add_argument("--field")
    p.add_argument("--pool")
    p.add_argument("--royale")
    p.add_argument("--matches", type=int, default=600)
    p.add_argument("--series", type=int, default=1, help="matches per job with the same bot objects")
    p.add_argument("--players", type=int, default=6)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--workers", type=int, default=os.cpu_count())
    p.add_argument("--stack", type=int, default=1000)
    p.add_argument("--small-blind", type=int, default=10)
    p.add_argument("--big-blind", type=int, default=20)
    p.add_argument("--max-hands", type=int, default=100)
    p.add_argument("--timeout", type=float, default=5.0)
    p.add_argument("--out", help="write raw results + summary JSON here")
    p.add_argument("--label", default="")
    p.add_argument("--record-stacks", action="store_true", help="save per-hand stacks (utility fitting)")
    p.add_argument("--record-dir", help="save every state message the hero sees (JSONL.gz per match)")
    args = p.parse_args(argv)
    if not args.royale and not (args.hero and (args.field or args.pool)):
        p.error("use --royale, or --hero with --field or --pool")
    args.cfg = MatchConfig(starting_stack=args.stack, small_blind=args.small_blind, big_blind=args.big_blind,
                           max_hands=args.max_hands, timeout=args.timeout, record_stacks=args.record_stacks)

    global RECORD_DIR
    if args.record_dir:
        Path(args.record_dir).mkdir(parents=True, exist_ok=True)
        RECORD_DIR = args.record_dir
    jobs = build_jobs(args)
    start = time.time()
    matches = []
    ctx = mp.get_context("fork")
    with ctx.Pool(min(args.workers, len(jobs))) as pool:
        for i, out in enumerate(pool.imap_unordered(_job, jobs, chunksize=1)):
            matches.extend(out)
            if (i + 1) % max(1, len(jobs) // 10) == 0:
                print(f"  {i + 1}/{len(jobs)} jobs, {time.time() - start:.0f}s", file=sys.stderr, flush=True)
    elapsed = time.time() - start
    rows = summarize(matches, args.big_blind, focus=f"{args.hero} (hero)" if args.hero else None)
    print(f"\n{args.label} {len(matches)} matches, {sum(m['hands'] for m in matches)} hands, "
          f"{elapsed:.0f}s on {args.workers} workers")
    print(format_table(rows))
    for r in rows:
        if r["problems"]:
            print(f"  {r['strategy']}: " + "; ".join(f"{k} x{v}" for k, v in sorted(r["problems"].items(), key=lambda kv: -kv[1])[:4]))
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        meta = {k: v for k, v in vars(args).items() if k != "cfg"}
        meta["cfg"] = vars(args.cfg)
        out.write_text(json.dumps({"meta": meta, "elapsed_s": elapsed, "summary": rows}, indent=1))
        raw = out.with_suffix(".matches.json")
        raw.write_text(json.dumps([{"seed": m["seed"], "hands": m["hands"], "stacks": m.get("stacks", []),
                                    "hero_seat": m.get("hero_seat"),
                                    "seats": [{k: v for k, v in s.items() if k != "times"} for s in m["seats"]]}
                                   for m in matches]))
    return rows


if __name__ == "__main__":
    main()
