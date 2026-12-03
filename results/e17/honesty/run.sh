#!/usr/bin/env bash
# Bet-honesty rows (real cards, arena only) for fitting the bluff read. New seeds 7851-7859.
set -e
cd "$(dirname "$0")/../../.."
PY="nice -n 5 .venv/bin/python"
O=results/e17/honesty
TRAIN=v1,v2,rangeev,calling_station,fold_bot,maniac,mirror,mirror_loose,mirror_tight,nit,random_bot,stab_bot,gen_eq,gen_chart,gen_shove,gavin
$PY -m bench.bet_honesty --pool $TRAIN --players 6 --matches 300 --seed 7851 --dump $O/train_six.jsonl > $O/train_six.md
$PY -m bench.bet_honesty --field gavin,v2,v1,nit,maniac --matches 150 --seed 7852 --dump $O/live_six.jsonl > $O/live_six.md
$PY -m bench.bet_honesty --pool $TRAIN --players 3 --matches 200 --seed 7853 --dump $O/train_three.jsonl > $O/train_three.md
for o in v1 v2 nit maniac gavin calling_station rangeev gen_eq gen_chart mirror_tight stab_bot; do
  $PY -m bench.bet_honesty --field $o --players 2 --matches 80 --seed 7854 --dump $O/hu_$o.jsonl > $O/hu_$o.md
done
# held out (never used for fitting)
$PY -m bench.bet_honesty --pool gen_lag,gen_passive,gen_eq1,gen_tilt --players 6 --matches 200 --seed 7855 --dump $O/heldout_six.jsonl > $O/heldout_six.md
for o in gen_lag gen_passive gen_eq1 gen_tilt; do
  $PY -m bench.bet_honesty --field $o --players 2 --matches 80 --seed 7856 --dump $O/hu_heldout_$o.jsonl > $O/hu_heldout_$o.md
done
echo done > $O/DONE
