#!/usr/bin/env bash
# E17 validation. Rule fixed BEFORE the tuning result is seen (2026-12-02):
#   candidate apex_e17   = models/final_config.json (E15b, the live bot) + the CMA-ES final mean of
#                          train/tune_noise.py (bluff read noise_map, mu_floor_hu, raise_margin)
#   candidate apex_e17_sd = apex_e17 + showdown correction of the bluff read (learn_noise)
#   baseline  apex_final  = the live bot (E15b)
#   New seeds 9701/9702 (never used). Paired: every hero plays identical matches.
#   ADOPT apex_e17 if its paired win-rate difference vs apex_final is positive with the 95% CI
#   above 0 on the class table ('live'), and no field has a 95% CI entirely below 0.
#   Prefer apex_e17_sd over apex_e17 only if it is ahead on live_series (memory across games)
#   and not significantly behind anywhere.
set -e
cd "$(dirname "$0")/../.."
until [ -f results/e17/tune/final.json ]; do sleep 30; done
.venv/bin/python - <<'PY'
import json
base = json.load(open("models/final_config.json"))
tuned = json.load(open("results/e17/tune/final.json"))["overrides"]
cfg = json.loads(json.dumps(base))
cfg["config"].update({k: v for k, v in tuned.items() if k != "params"})
cfg["params"].update(tuned.get("params", {}))
cfg["source"] = ("E17: E15b live config + bluff read (frequency map noise_map), heads-up risk floor and raise "
                 "margin tuned by CMA-ES (train/tune_noise.py, results/e17/tune/final.json)")
json.dump(cfg, open("models/e17_config.json", "w"), indent=1)
PY
PY=.venv/bin/python
$PY -m bench.validate --heroes apex_final,apex_e17,apex_e17_sd --fields live,live_series,heldout,legacy,mixed,classmix \
    --matches 1200 --seed 9701 --out results/e17/validation > results/e17/validation.log 2>&1
for opp in gavin v2 v1 nit maniac; do
  for hero in apex_final apex_e17 apex_e17_sd; do
    $PY -m arena.tournament --hero $hero --field $opp --players 2 --matches 600 --seed 9702 \
        --out results/e17/validation/hu_$opp"__"$hero.json > /dev/null 2>&1
  done
done
$PY -m bench.validate_paired results/e17/validation apex_e17 > results/e17/validation/paired_e17.md
$PY -m bench.validate_paired results/e17/validation apex_e17_sd > results/e17/validation/paired_e17_sd.md
echo done > results/e17/VALIDATED
