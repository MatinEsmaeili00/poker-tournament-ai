#!/usr/bin/env bash
# Which of our bluffs are wrong? Live bot vs E17c (bluff read), class table and heads-up vs v1. Seed 9741.
set -e
cd "$(dirname "$0")/../.."
O=results/e17/bluff
for hero in apex_final apex_e17c; do
  .venv/bin/python -m bench.leaks --hero $hero --field gavin,v2,v1,nit,maniac --matches 300 --seed 9741 \
      --label "live table, $hero" --out $O/wrong_live_$hero.json > /dev/null 2>&1
  .venv/bin/python -m bench.leaks --hero $hero --field v1 --players 2 --matches 300 --seed 9741 \
      --label "heads-up vs v1, $hero" --out $O/wrong_hu_v1_$hero.json > /dev/null 2>&1
done
echo done > $O/WRONG_DONE
