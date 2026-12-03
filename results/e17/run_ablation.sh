#!/usr/bin/env bash
# E17 ablation. The pre-registered validation REJECTED apex_e17 (live +4.2 ± 2.8 pp, but held-out
# families -5.0 ± 2.9 pp and heads-up nit -1.7 ± 1.0 pp entirely below 0). Which of its three changes
# costs the held-out field? Rule fixed BEFORE these results are seen (2026-12-02):
#   N = the tuned bluff read (noise_map), H = heads-up risk floor 17.4, R = raise margin 0.026
#   each added alone to the live bot (apex_final), new seed 9721, 1200 matches on 'live' and 'heldout'.
#   A component is KEPT if its live paired diff vs apex_final is > 0 and its heldout 95% CI is not
#   entirely below 0. The kept components form the candidate E17c, validated on fresh seeds
#   (9731/9732) with the same adoption rule as before.
set -e
cd "$(dirname "$0")/../.."
OUT=results/e17/ablation
mkdir -p $OUT
PY=.venv/bin/python
N='"noise_map":{"post_raise":[-0.2928,4.2784],"pf_raise":[0.1016,0.0],"call":0.1282}'
H='"mu_floor_hu":17.3581'
R='"params":{"raise_margin":0.026}'
declare -A V=(
  [final]="{}"
  [N]="{$N}"
  [H]="{$H}"
  [R]="{$R}"
  [NHR]="{$N,$H,$R}"
)
for v in final N H R NHR; do
  hero="apex_final:${V[$v]}"
  [ -f $OUT/live__$v.json ] || $PY -m arena.tournament --hero "$hero" --field gavin,v2,v1,nit,maniac \
      --matches 1200 --seed 9721 --out $OUT/live__$v.json > /dev/null 2>&1
  [ -f $OUT/heldout__$v.json ] || $PY -m arena.tournament --hero "$hero" --pool gen_lag,gen_passive,gen_eq1,gen_tilt \
      --matches 1200 --seed 9721 --out $OUT/heldout__$v.json > /dev/null 2>&1
done
$PY -m bench.validate_paired $OUT final > $OUT/paired.md
echo done > $OUT/DONE
