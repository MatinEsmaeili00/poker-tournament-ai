#!/usr/bin/env bash
# E17 diagnosis: judge every Apex decision against the opponents' real cards.
set -e
cd "$(dirname "$0")/../.."
PY=.venv/bin/python
for opp in gavin v2 maniac v1 nit; do
  $PY -m bench.leaks --hero apex_final --field $opp --players 2 --matches 400 --seed 7701 \
      --label "heads-up vs $opp" --out results/e17/leaks_hu_$opp > /dev/null
done
$PY -m bench.leaks --hero apex_final --field gavin,v2,v1,nit,maniac --matches 400 --seed 7702 \
    --label "live six-seat table" --out results/e17/leaks_six_live > /dev/null
$PY -m bench.leaks --hero apex_final --pool v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,stab_bot,gen_eq,gen_chart,gen_shove --matches 400 --seed 7703 \
    --label "training pool (15 types)" --out results/e17/leaks_six_train > /dev/null
echo done
