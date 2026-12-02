#!/usr/bin/env bash
# E15b: the trained map with the lower bound raised to the E10 value (26.53), on NEW seeds.
cd "$(dirname "$0")/../.."
.venv/bin/python -m bench.validate --heroes apex_v1,apex_adaptive2 --matches 1200 --seed 9601 --out results/e15/validation2 > results/e15/validation2.log 2>&1
.venv/bin/python -m bench.validate_paired results/e15/validation2 apex_adaptive2 > results/e15/validation2/paired.md
.venv/bin/python -m bench.vs_each --heroes apex_v1,apex_adaptive2 --matches 200 --seed 9602 --out results/e15/vs_each2 > results/e15/vs_each2.md 2>&1
echo done > results/e15/VALIDATED2
