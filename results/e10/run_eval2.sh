#!/usr/bin/env bash
# E10b: the tuned decision parameters with chip EV (no utility), paired on the standard pool.
cd "$(dirname "$0")/../.."
until [ -f results/e10/tuned.json ]; do sleep 15; done
NAME=$(.venv/bin/python -c "
import json
from apex.tunable import bot_name
d = json.load(open('results/tune/run1/final_params.json'))
print(bot_name(d['final_mean'], tournament=False))")
POOL=v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,stab_bot
.venv/bin/python -m arena.tournament --hero "$NAME" --pool $POOL --matches 2400 --seed 21 --label "E10b tuned chip-EV" --out results/e10/tuned_chipev.json > results/e10/tuned_chipev.txt 2>&1
