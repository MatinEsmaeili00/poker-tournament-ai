#!/usr/bin/env bash
# E10 evaluation: tuned CMA-ES mean parameters vs defaults on the standard pool (paired, seed 21).
cd "$(dirname "$0")/../.."
until [ -f results/e11/apex_end30.json ]; do sleep 15; done
NAME=$(.venv/bin/python -c "
import json
from apex.tunable import bot_name
d = json.load(open('results/tune/run1/final_params.json'))
print(bot_name(d['final_mean'], tournament=True))")
echo "$NAME" > results/e10/tuned_name.txt
POOL=v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,stab_bot
.venv/bin/python -m arena.tournament --hero "$NAME" --pool $POOL --matches 2400 --seed 21 --label "E10 tuned" --out results/e10/tuned.json > results/e10/tuned.txt 2>&1
