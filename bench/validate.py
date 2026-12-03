"""
Final validation on data never used for development or tuning.

Fields (new seed range, never used before):
  heldout   only the TEST generated families (gen_lag, gen_passive, gen_eq1, gen_tilt)
  legacy    the 12 existing bots
  mixed     existing bots + every generated family (train and test)
  series    'mixed', but 5 consecutive matches with the same opponents (instructor restarts):
            tests memory of opponents across matches
  live      the CSC 4444 class table (challenger, V2, v1, nit, maniac), fixed lineup (E17)
  live_series  the same table, 5 consecutive matches (models kept, as on the live server)
  classmix  'mixed' + the challenger (needs its checkout, arena/challenger.py)

Every hero plays the identical matches (same lineups, seats, decks), so the comparison is paired.

    python -m bench.validate --heroes apex_final,v2,rangeev,v1 --matches 1200
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

FIELDS = {
    "heldout": "gen_lag,gen_passive,gen_eq1,gen_tilt",
    "legacy": "v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,stab_bot",
    "mixed": ("v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,"
              "stab_bot,gen_eq,gen_chart,gen_shove,gen_lag,gen_passive,gen_eq1,gen_tilt"),
    "live": "gavin,v2,v1,nit,maniac",
    "classmix": ("v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,"
                 "stab_bot,gen_eq,gen_chart,gen_shove,gen_lag,gen_passive,gen_eq1,gen_tilt,gavin"),
}
# field -> (opponent list, --field (fixed lineup) instead of --pool, series length)
LAYOUT = {"series": ("mixed", False, 5), "live": ("live", True, 1), "live_series": ("live", True, 5)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--heroes", default="apex,v2,rangeev,v1")
    ap.add_argument("--matches", type=int, default=1200)
    ap.add_argument("--seed", type=int, default=9001)
    ap.add_argument("--fields", default="heldout,legacy,mixed,series")
    ap.add_argument("--out", default="results/validation")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    table = {}
    for field in a.fields.split(","):
        name, fixed, series = LAYOUT.get(field, (field, False, 1))
        pool = FIELDS[name]
        for hero in a.heroes.split(","):
            path = out / f"{field}__{hero}.json"
            if not path.exists():
                cmd = [sys.executable, "-m", "arena.tournament", "--hero", hero, "--field" if fixed else "--pool", pool,
                       "--matches", str(a.matches), "--seed", str(a.seed), "--out", str(path)]
                if series > 1:
                    cmd += ["--series", str(series)]
                subprocess.run(cmd, check=True, capture_output=True)
            rows = json.loads(path.read_text())["summary"]
            r = next(x for x in rows if x["strategy"] == f"{hero} (hero)")
            table[(field, hero)] = r
            print(f"{field:<8} {hero:<14} win {100 * r['win_rate']:5.1f}% ± {100 * r['win_ci95']:.1f}  chips {r['mean_chips']:6.0f}  "
                  f"bust {100 * r['bust_rate']:3.0f}%  bb/100 {r['bb_per_100']:+7.1f}  ms {r['lat_mean_ms']:.1f}/{r['lat_p99_ms']:.0f}/"
                  f"{r['lat_max_ms']:.0f}  illegal {r['illegal']}  timeouts {r['timeouts']}  errors {r['errors']}", flush=True)
    lines = ["| field | hero | win rate | mean chips | bust | bb/100 | latency ms mean/p99/max | illegal | timeouts | errors |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for (field, hero), r in table.items():
        lines.append(f"| {field} | {hero} | {100 * r['win_rate']:.1f}% ± {100 * r['win_ci95']:.1f} | {r['mean_chips']:.0f} | "
                     f"{100 * r['bust_rate']:.0f}% | {r['bb_per_100']:+.1f} | {r['lat_mean_ms']:.1f}/{r['lat_p99_ms']:.0f}/"
                     f"{r['lat_max_ms']:.0f} | {r['illegal']} | {r['timeouts']} | {r['errors']} |")
    (out / "summary.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
