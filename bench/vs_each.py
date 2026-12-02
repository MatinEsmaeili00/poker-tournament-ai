"""
Leak finder: the hero against 5 copies of each opponent type, for several heroes, same seeds.

    python -m bench.vs_each --heroes apex_fix,v2 --matches 200

Prints a table of hero win rate and bb/100 per opponent type. A type where one hero is far
below another is a leak to investigate (that is how the nit leak, E7, was found).
"""

import argparse
import re
import json
import subprocess
import sys
from pathlib import Path

TYPES = ("calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,stab_bot,v1,v2,rangeev,"
         "gen_eq,gen_chart,gen_shove,gen_lag,gen_passive,gen_eq1,gen_tilt")


def run(hero, opp, matches, seed, out_dir):
    safe = re.sub(r"[^A-Za-z0-9_.=-]+", "_", hero).strip("_")
    out = Path(out_dir) / f"{safe}__{opp}.json"
    if not out.exists():
        subprocess.run([sys.executable, "-m", "arena.tournament", "--hero", hero, "--field", ",".join([opp] * 5),
                        "--matches", str(matches), "--seed", str(seed), "--out", str(out)],
                       check=True, capture_output=True)
    rows = json.loads(out.read_text())["summary"]
    row = next(r for r in rows if r["strategy"] == f"{hero} (hero)")
    return row["win_rate"], row["win_ci95"], row["bb_per_100"], row["bust_rate"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--heroes", default="apex_fix,v2")
    ap.add_argument("--types", default=TYPES)
    ap.add_argument("--matches", type=int, default=200)
    ap.add_argument("--seed", type=int, default=81)
    ap.add_argument("--out", default="results/vs_each")
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    heroes = a.heroes.split(";") if ";" in a.heroes else a.heroes.split(",")
    print("| opponents (x5) | " + " | ".join(f"{h} win / bb100 / bust" for h in heroes) + " |")
    print("|---|" + "---|" * len(heroes))
    totals = {h: [] for h in heroes}
    for opp in a.types.split(","):
        cells = []
        for h in heroes:
            w, ci, bb, bust = run(h, opp, a.matches, a.seed, a.out)
            totals[h].append(w)
            cells.append(f"{100 * w:.1f}% ±{100 * ci:.0f} / {bb:+.0f} / {100 * bust:.0f}%")
        print(f"| {opp} | " + " | ".join(cells) + " |", flush=True)
    print("| **mean** | " + " | ".join(f"**{100 * sum(v) / len(v):.1f}%**" for v in totals.values()) + " |")


if __name__ == "__main__":
    main()
