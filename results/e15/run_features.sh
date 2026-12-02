#!/usr/bin/env bash
# E15 data: the reference bot (apex_final) against many opponent types, with its end-of-match
# table read (opponent-model style numbers) and its chips/hand. TEST families are excluded
# from fitting (held out). Runs after the E14 oracle sweep.
cd "$(dirname "$0")/../.."
until grep -q "mean" results/e14/vs_each_mu.md; do sleep 20; done
TYPES=calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,stab_bot,v1,v2,rangeev,gen_eq,gen_chart,gen_shove
.venv/bin/python -m bench.vs_each --heroes apex_final --types $TYPES --matches 200 --seed 1501 --out results/e15/features > results/e15/features/vs_each.md 2>&1
POOL=v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,stab_bot,gen_eq,gen_chart,gen_shove
.venv/bin/python -m arena.tournament --hero apex_final --pool $POOL --matches 2400 --seed 1502 --out results/e15/features/mixed_train.json > results/e15/features/mixed_train.txt 2>&1
echo done > results/e15/features/DONE
