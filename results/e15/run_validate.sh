#!/usr/bin/env bash
# E15 validation (rule fixed before seeing the training result): the CMA-ES final mean model goes
# into models/adaptive_config.json (= final config + adaptive mu), then it plays new seeds against
# apex_v1 (the E10 final config) on every field, paired. Held-out families are in 'heldout',
# 'mixed', 'series' and the per-type table; none was used to fit or train the risk model.
cd "$(dirname "$0")/../.."
until [ -f results/e15/tune/final_model.json ]; do sleep 30; done
.venv/bin/python - <<'PY'
import json
base = json.load(open("models/final_config_v1.json"))
model = json.load(open("results/e15/tune/final_model.json"))
cfg = dict(base)
cfg["config"] = {**base["config"], "adaptive_mu": True, "mu_bounds": model["bounds"],
                 "mu_model": {"intercept": model["intercept"], "coef": model["coef"]}}
cfg["source"] = ("E15: E10 final config + table-adaptive risk attitude (train/tune_mu.py final mean, "
                 "results/e15/tune/final_model.json)")
json.dump(cfg, open("models/adaptive_config.json", "w"), indent=1)
PY
MIXED=v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,stab_bot,gen_eq,gen_chart,gen_shove,gen_lag,gen_passive,gen_eq1,gen_tilt
.venv/bin/python -m bench.validate --heroes apex_v1,apex_adaptive --matches 1200 --seed 9501 --out results/e15/validation > results/e15/validation.log 2>&1
.venv/bin/python -m arena.tournament --hero apex_adaptive_mem --pool $MIXED --series 5 --matches 1200 --seed 9501 \
    --out results/e15/validation/series__apex_adaptive_mem.json > /dev/null 2>&1
.venv/bin/python -m bench.validate_paired results/e15/validation apex_v1 > results/e15/validation/paired.md
.venv/bin/python -m bench.vs_each --heroes apex_v1,apex_adaptive --matches 200 --seed 9502 --out results/e15/vs_each > results/e15/vs_each.md 2>&1
echo done > results/e15/VALIDATED
