#!/usr/bin/env bash
# E15 training: CMA-ES over the table-read -> risk-attitude coefficients, TRAIN types only.
# Start: mu = 20 + 1.2 * (predicted chips/hand) from results/e15/drift_model.json, the linear
# relation between the E14 oracle's best mu and the bot's realized chips/hand.
cd "$(dirname "$0")/../.."
until [ -f results/e16/DONE ]; do sleep 20; done
START=$(.venv/bin/python -c "
import json
d = json.load(open('results/e15/drift_model.json'))
keep = ('vpip', 'pfr', 'a_post', 'a_pf')
print(json.dumps({'intercept': 20 + 1.2 * d['intercept'], 'coef': {k: 1.2 * d['coef'][k] for k in keep}}))")
echo "$START" > results/e15/tune_start.json
.venv/bin/python -m train.tune_mu --generations 8 --popsize 8 --matches 300 --start "$START" --out results/e15/tune > results/e15/tune.log 2>&1
