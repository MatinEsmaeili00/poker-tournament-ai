# Leak report live table, apex_e17c

300 matches, hero win rate 30.0%, 18944 hands dealt, 27393 decisions

## Chip flow (chips per 100 hands)

| | chips/100 |
|---|---:|
| hands we took to showdown | +684 |
| hands without our showdown (we or they folded) | -79 |
| total | +604 |

| net chips per match from/to | chips |
|---|---:|
| v2 | -44.4 |
| gavin | -26.9 |
| nit | +86.9 |
| maniac | +130.3 |
| v1 | +235.6 |

## Preflop, facing a raise

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 8170 | 77% | 16% | 6% | 0.37 | 0.36 | 0.38 | -0.019 | 39% of folds | 1293 | 13% of calls | 136 |
| gavin | 2529 | 77% | 16% | 7% | 0.34 | 0.36 | 0.38 | -0.023 | 49% of folds | 110 | 13% of calls | 16 |
| maniac | 1917 | 92% | 7% | 1% | 0.48 | 0.35 | 0.39 | -0.032 | 26% of folds | 1073 | 20% of calls | 76 |
| nit | 570 | 86% | 7% | 7% | 0.34 | 0.31 | 0.25 | +0.058 | 20% of folds | 5 | 43% of calls | 2 |
| v1 | 116 | 52% | 41% | 8% | 0.28 | 0.39 | 0.34 | +0.054 | 53% of folds | 6 | 21% of calls | 3 |
| v2 | 3038 | 68% | 22% | 10% | 0.33 | 0.37 | 0.39 | -0.025 | 46% of folds | 98 | 9% of calls | 38 |

## Postflop, facing a bet

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 3155 | 44% | 45% | 11% | 0.27 | 0.41 | 0.43 | -0.014 | 29% of folds | 362 | 29% of calls | 487 |
| gavin | 1118 | 43% | 49% | 9% | 0.26 | 0.41 | 0.45 | -0.043 | 35% of folds | 101 | 25% of calls | 111 |
| nit | 54 | 57% | 31% | 11% | 0.29 | 0.48 | 0.18 | +0.299 | 0% of folds | 0 | 59% of calls | 6 |
| v1 | 550 | 63% | 29% | 7% | 0.29 | 0.36 | 0.25 | +0.114 | 8% of folds | 55 | 44% of calls | 79 |
| v2 | 1433 | 37% | 49% | 13% | 0.27 | 0.44 | 0.49 | -0.053 | 38% of folds | 206 | 28% of calls | 291 |

| street / price | n | fold | real eq of folded hands | price | bad folds |
|---|---:|---:|---:|---:|---:|
| FLOP 0.00-0.25 | 533 | 34% | 0.30 | 0.23 | 49% |
| FLOP 0.25-0.34 | 1370 | 47% | 0.25 | 0.28 | 28% |
| FLOP 0.34-1.00 | 113 | 73% | 0.09 | 0.42 | 2% |
| TURN 0.00-0.25 | 283 | 34% | 0.44 | 0.22 | 57% |
| TURN 0.25-0.34 | 483 | 41% | 0.24 | 0.28 | 24% |
| TURN 0.34-1.00 | 26 | 73% | 0.10 | 0.42 | 11% |
| RIVER 0.00-0.25 | 78 | 29% | 0.28 | 0.21 | 30% |
| RIVER 0.25-0.34 | 238 | 53% | 0.14 | 0.28 | 16% |
| RIVER 0.34-1.00 | 31 | 81% | 0.04 | 0.41 | 4% |

## Our own postflop bets and raises (judged by the real cards)

| kind | per 100 hands | share of our bets | believed eq | real eq | hand won without showdown | mean hand result (chips) | heads-up: won without showdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| bluff (real eq < 0.33) | 3.3 | 24% | 0.35 | 0.16 | 33% | -214 | 34% of 619 |
| thin / semi-bluff (0.33-0.50) | 0.7 | 5% | 0.45 | 0.42 | 48% | -20 | 51% of 124 |
| value (>= 0.50) | 9.8 | 71% | 0.72 | 0.86 | 61% | +253 | 61% of 1829 |

| our bets with real eq < 0.33 | n | believed eq | real eq | won without showdown | mean hand result |
|---|---:|---:|---:|---:|---:|
| deliberate bluff (believed eq < 0.33) | 362 | 0.19 | 0.15 | 45% | -93 |
| wrong bluff: thought it was close (0.33-0.50) | 90 | 0.40 | 0.19 | 33% | -157 |
| wrong bluff: thought it was value (>= 0.50) | 180 | 0.64 | 0.15 | 9% | -484 |

| heads-up bluff against | bluffs | he folded (we won without showdown) | mean hand result |
|---|---:|---:|---:|
| gavin | 279 | 33% | -202 |
| v2 | 261 | 43% | -170 |
| v1 | 70 | 1% | -352 |
| nit | 9 | 33% | -652 |

- PREFLOP unopened: 537 spots, bets 21%, believed eq 0.46 vs real 0.50
- FLOP unopened: 2845 spots, bets 53%, believed eq 0.49 vs real 0.54
- TURN unopened: 1694 spots, bets 31%, believed eq 0.48 vs real 0.55
- RIVER unopened: 1243 spots, bets 22%, believed eq 0.46 vs real 0.55
