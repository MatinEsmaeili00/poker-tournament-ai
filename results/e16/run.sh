#!/usr/bin/env bash
# E16: priors fitted on the Hugging Face bot table (optimatechlabs/signed-poker-hands-10m) vs the
# default priors, the final bot, standard pool, paired (seed 21, same as E3-E10).
cd "$(dirname "$0")/../.."
until [ -f results/e15/features/DONE ]; do sleep 20; done
POOL=v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,stab_bot
.venv/bin/python -m arena.tournament --hero apex_final --pool $POOL --matches 2400 --seed 21 --out results/e16/apex_final.json > results/e16/apex_final.txt 2>&1
.venv/bin/python -m arena.tournament --hero 'apex_final:{"priors_path":"models/priors_hf_bots.json"}' --pool $POOL --matches 2400 --seed 21 --out results/e16/hf_bots.json > results/e16/hf_bots.txt 2>&1
.venv/bin/python -m bench.paired results/e16/apex_final.matches.json results/e16/hf_bots.matches.json > results/e16/paired.txt
echo done > results/e16/DONE
