#!/usr/bin/env bash
# E17c validation. Rule fixed BEFORE the results are seen (2026-12-03), the same as for E17:
#   candidate apex_e17c = the live bot (models/final_config.json, E15b) + the tuned bluff read
#                         (noise_map) + raise margin 0.026 (components kept by the ablation; the
#                         heads-up floor was dropped)   -> models/e17c_config.json
#   baseline  apex_final = the live bot. Fresh seeds 9731 (six seats) / 9732 (heads-up). Paired.
#   ADOPT apex_e17c if its paired win-rate difference vs apex_final is positive with the 95% CI above 0
#   on the class table ('live'), and no field has a 95% CI entirely below 0.
# Then the bluff experiment (run_bluff.sh) runs on top of whichever bot the rule selects.
set -e
cd "$(dirname "$0")/../.."
PY=.venv/bin/python
OUT=results/e17/e17c
$PY -m bench.validate --heroes apex_final,apex_e17c --fields live,live_series,heldout,legacy,mixed,classmix \
    --matches 1200 --seed 9731 --out $OUT > results/e17/e17c.log 2>&1
for opp in gavin v2 v1 nit maniac; do
  for hero in apex_final apex_e17c; do
    [ -f $OUT/hu_$opp"__"$hero.json ] || $PY -m arena.tournament --hero $hero --field $opp --players 2 \
        --matches 600 --seed 9732 --out $OUT/hu_$opp"__"$hero.json > /dev/null 2>&1
  done
done
$PY -m bench.validate_paired $OUT apex_e17c > $OUT/paired_e17c.md
$PY - <<'PY' > $OUT/DECISION
from pathlib import Path
from bench.paired import compare
out = Path("results/e17/e17c")
fields = sorted(p.name.split("__")[0] for p in out.glob("*__apex_e17c.matches.json"))
res = {f: compare(out / f"{f}__apex_final.matches.json", out / f"{f}__apex_e17c.matches.json")["win"] for f in fields}
live_ok = res["live"][0] - res["live"][1] > 0
worse = [f for f, (d, ci) in res.items() if d + ci < 0]
adopt = live_ok and not worse
print("ADOPT" if adopt else "REJECT")
for f, (d, ci) in res.items():
    print(f"{f} {100 * d:+.1f} ± {100 * ci:.1f}")
print("fields entirely below 0:", worse or "none")
PY
cat $OUT/DECISION
if head -1 $OUT/DECISION | grep -q ADOPT; then BASE=models/e17c_config.json; else BASE=models/final_config.json; fi
bash results/e17/run_bluff.sh $BASE > results/e17/bluff.log 2>&1
