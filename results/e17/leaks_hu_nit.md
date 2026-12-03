# Leak report heads-up vs nit

400 matches, hero win rate 99.5%, 32190 hands dealt, 18097 decisions

## Chip flow (chips per 100 hands)

| | chips/100 |
|---|---:|
| hands we took to showdown | -60 |
| hands without our showdown (we or they folded) | +1190 |
| total | +1130 |

| net chips per match from/to | chips |
|---|---:|
| nit | +909.5 |

## Preflop, facing a raise

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 1721 | 75% | 14% | 11% | 0.33 | 0.39 | 0.29 | +0.106 | 30% of folds | 9 | 65% of calls | 9 |
| nit | 1721 | 75% | 14% | 11% | 0.33 | 0.39 | 0.29 | +0.106 | 30% of folds | 9 | 65% of calls | 9 |

## Postflop, facing a bet

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 179 | 70% | 20% | 10% | 0.28 | 0.34 | 0.25 | +0.090 | 12% of folds | 11 | 49% of calls | 4 |
| nit | 179 | 70% | 20% | 10% | 0.28 | 0.34 | 0.25 | +0.090 | 12% of folds | 11 | 49% of calls | 4 |

| street / price | n | fold | real eq of folded hands | price | bad folds |
|---|---:|---:|---:|---:|---:|
| FLOP 0.00-0.25 | 11 | 9% | 0.22 | 0.20 | 100% |
| FLOP 0.25-0.34 | 134 | 73% | 0.14 | 0.29 | 8% |
| TURN 0.00-0.25 | 8 | 50% | 0.31 | 0.17 | 50% |
| TURN 0.25-0.34 | 21 | 95% | 0.26 | 0.30 | 20% |
| RIVER 0.25-0.34 | 5 | 60% | 0.00 | 0.29 | 0% |

- FLOP unopened: 178 spots, bets 56%, believed eq 0.57 vs real 0.41
- TURN unopened: 43 spots, bets 23%, believed eq 0.55 vs real 0.45
- RIVER unopened: 18 spots, bets 17%, believed eq 0.61 vs real 0.42
