# Leak report heads-up vs v1

400 matches, hero win rate 83.8%, 10333 hands dealt, 34547 decisions

## Chip flow (chips per 100 hands)

| | chips/100 |
|---|---:|
| hands we took to showdown | +4100 |
| hands without our showdown (we or they folded) | -1520 |
| total | +2580 |

| net chips per match from/to | chips |
|---|---:|
| v1 | +666.5 |

## Preflop, facing a raise

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 1086 | 67% | 30% | 3% | 0.28 | 0.39 | 0.35 | +0.034 | 67% of folds | 48 | 20% of calls | 5 |
| v1 | 1086 | 67% | 30% | 3% | 0.28 | 0.39 | 0.35 | +0.034 | 67% of folds | 48 | 20% of calls | 5 |

## Postflop, facing a bet

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 3779 | 78% | 19% | 3% | 0.29 | 0.30 | 0.27 | +0.031 | 15% of folds | 1734 | 25% of calls | 117 |
| v1 | 3779 | 78% | 19% | 3% | 0.29 | 0.30 | 0.27 | +0.031 | 15% of folds | 1734 | 25% of calls | 117 |

| street / price | n | fold | real eq of folded hands | price | bad folds |
|---|---:|---:|---:|---:|---:|
| FLOP 0.00-0.25 | 12 | 33% | 0.88 | 0.19 | 100% |
| FLOP 0.25-0.34 | 1901 | 75% | 0.17 | 0.29 | 13% |
| TURN 0.00-0.25 | 37 | 41% | 0.65 | 0.18 | 73% |
| TURN 0.25-0.34 | 915 | 81% | 0.19 | 0.30 | 18% |
| RIVER 0.00-0.25 | 63 | 51% | 0.62 | 0.17 | 69% |
| RIVER 0.25-0.34 | 851 | 85% | 0.08 | 0.30 | 10% |

- PREFLOP unopened: 4297 spots, bets 9%, believed eq 0.49 vs real 0.52
- FLOP unopened: 8243 spots, bets 34%, believed eq 0.52 vs real 0.54
- TURN unopened: 6668 spots, bets 25%, believed eq 0.52 vs real 0.57
- RIVER unopened: 5345 spots, bets 24%, believed eq 0.52 vs real 0.59
