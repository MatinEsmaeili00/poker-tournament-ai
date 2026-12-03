#!/usr/bin/env bash
# E17b: does Apex win more if it bluffs more (or less)? Rule fixed BEFORE any result is seen (2026-12-02).
#
# Apex already bluffs: a bet's value includes the chips it wins when everyone folds (fold equity
# from each opponent's learned P(continue | price), apex/decision.py). Two knobs move that:
#   continue_scale  (new)  x every opponent's P(continue) when we consider a bet: 0.85/0.70 = assume
#                          they fold more = bluff more; 1.20 = assume they call more = bluff less
#   raise_margin    (tuned 0.026) a bet must beat checking/calling by this share of the pot:
#                          0 = bet more (bluffs and thin value), 0.08 = bet less
# Base = the bot chosen by the E17 validation ($1: a config path). New seeds 9711-9714, paired
# (every variant plays identical matches).
#   "Bluffing more helps" only if a bluff-more variant's paired win-rate difference vs the base has
#   its 95% CI above 0 on the class table ('live') and is not significantly below 0 on 'mixed'.
#   Same rule for "bluffing less helps". Otherwise the current amount of bluffing stays.
set -e
cd "$(dirname "$0")/../.."
BASE=${1:-models/e17_config.json}
OUT=results/e17/bluff
mkdir -p $OUT
PY=.venv/bin/python
declare -A V=(
  [base]="{\"config_path\":\"$BASE\"}"
  [fold085]="{\"config_path\":\"$BASE\",\"params\":{\"continue_scale\":0.85}}"
  [fold070]="{\"config_path\":\"$BASE\",\"params\":{\"continue_scale\":0.70}}"
  [call120]="{\"config_path\":\"$BASE\",\"params\":{\"continue_scale\":1.20}}"
  [margin0]="{\"config_path\":\"$BASE\",\"params\":{\"raise_margin\":0.0}}"
  [margin8]="{\"config_path\":\"$BASE\",\"params\":{\"raise_margin\":0.08}}"
)
for v in base fold085 fold070 call120 margin0 margin8; do
  hero="apex_final:${V[$v]}"
  [ -f $OUT/live__$v.json ] || $PY -m arena.tournament --hero "$hero" --field gavin,v2,v1,nit,maniac \
      --matches 1200 --seed 9711 --out $OUT/live__$v.json > /dev/null 2>&1
  [ -f $OUT/mixed__$v.json ] || $PY -m arena.tournament --hero "$hero" \
      --pool v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,stab_bot,gen_eq,gen_chart,gen_shove,gen_lag,gen_passive,gen_eq1,gen_tilt \
      --matches 1200 --seed 9712 --out $OUT/mixed__$v.json > /dev/null 2>&1
  for opp in gavin v2; do
    [ -f $OUT/hu_$opp"__"$v.json ] || $PY -m arena.tournament --hero "$hero" --field $opp --players 2 \
        --matches 600 --seed 9713 --out $OUT/hu_$opp"__"$v.json > /dev/null 2>&1
  done
done
$PY -m bench.validate_paired $OUT base > $OUT/paired.md
# how often each variant really bluffs and whether the bluffs work (real cards, measurement only)
for v in base fold070 call120; do
  [ -f $OUT/leaks_live_$v.md ] || $PY -m bench.leaks --hero "apex_final:${V[$v]}" --field gavin,v2,v1,nit,maniac \
      --matches 300 --seed 9714 --label "live table, $v" --out $OUT/leaks_live_$v.json > /dev/null 2>&1
done
echo done > $OUT/DONE
