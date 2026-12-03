# Leak report live table, fold070

300 matches, hero win rate 19.0%, 15072 hands dealt, 22310 decisions

## Chip flow (chips per 100 hands)

| | chips/100 |
|---|---:|
| hands we took to showdown | +719 |
| hands without our showdown (we or they folded) | -911 |
| total | -191 |

| net chips per match from/to | chips |
|---|---:|
| v2 | -235.5 |
| gavin | -160.8 |
| maniac | +20.3 |
| nit | +60.3 |
| v1 | +219.6 |

## Preflop, facing a raise

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 7608 | 74% | 7% | 19% | 0.37 | 0.35 | 0.38 | -0.027 | 39% of folds | 2061 | 17% of calls | 221 |
| gavin | 2360 | 73% | 5% | 23% | 0.34 | 0.35 | 0.39 | -0.033 | 50% of folds | 196 | 10% of calls | 3 |
| maniac | 1908 | 93% | 7% | 0% | 0.48 | 0.35 | 0.39 | -0.035 | 28% of folds | 1630 | 22% of calls | 159 |
| nit | 536 | 83% | 4% | 12% | 0.34 | 0.31 | 0.25 | +0.054 | 19% of folds | 19 | 35% of calls | 4 |
| v1 | 175 | 57% | 18% | 25% | 0.28 | 0.37 | 0.35 | +0.014 | 60% of folds | 9 | 19% of calls | 3 |
| v2 | 2629 | 62% | 8% | 30% | 0.33 | 0.36 | 0.39 | -0.034 | 45% of folds | 206 | 16% of calls | 52 |

## Postflop, facing a bet

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 2342 | 65% | 19% | 15% | 0.27 | 0.31 | 0.44 | -0.122 | 43% of folds | 1050 | 20% of calls | 151 |
| gavin | 764 | 65% | 19% | 16% | 0.25 | 0.30 | 0.45 | -0.142 | 51% of folds | 341 | 17% of calls | 33 |
| nit | 20 | 85% | 15% | 0% | 0.30 | 0.26 | 0.25 | +0.007 | 18% of folds | 4 | 33% of calls | 0 |
| v1 | 436 | 74% | 19% | 8% | 0.29 | 0.29 | 0.25 | +0.033 | 12% of folds | 84 | 31% of calls | 30 |
| v2 | 1122 | 62% | 20% | 18% | 0.27 | 0.33 | 0.50 | -0.171 | 53% of folds | 621 | 17% of calls | 88 |

| street / price | n | fold | real eq of folded hands | price | bad folds |
|---|---:|---:|---:|---:|---:|
| FLOP 0.00-0.25 | 493 | 56% | 0.39 | 0.22 | 62% |
| FLOP 0.25-0.34 | 1199 | 63% | 0.33 | 0.28 | 41% |
| FLOP 0.34-1.00 | 95 | 76% | 0.14 | 0.40 | 10% |
| TURN 0.00-0.25 | 147 | 71% | 0.47 | 0.21 | 63% |
| TURN 0.25-0.34 | 259 | 79% | 0.38 | 0.28 | 41% |
| TURN 0.34-1.00 | 18 | 89% | 0.16 | 0.38 | 12% |
| RIVER 0.00-0.25 | 33 | 64% | 0.62 | 0.20 | 62% |
| RIVER 0.25-0.34 | 94 | 87% | 0.13 | 0.30 | 15% |
| RIVER 0.34-1.00 | 4 | 75% | 0.33 | 0.38 | 33% |

## Our own postflop bets and raises (judged by the real cards)

| kind | per 100 hands | share of our bets | believed eq | real eq | hand won without showdown | mean hand result (chips) | heads-up: won without showdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| bluff (real eq < 0.33) | 6.5 | 33% | 0.30 | 0.17 | 25% | -232 | 25% of 946 |
| thin / semi-bluff (0.33-0.50) | 1.6 | 8% | 0.42 | 0.41 | 32% | +29 | 33% of 224 |
| value (>= 0.50) | 11.4 | 59% | 0.67 | 0.82 | 53% | +256 | 54% of 1657 |

| heads-up bluff against | bluffs | he folded (we won without showdown) | mean hand result |
|---|---:|---:|---:|
| gavin | 371 | 23% | -337 |
| v2 | 300 | 41% | -179 |
| v1 | 274 | 9% | -187 |
| nit | 1 | 100% | +70 |

- PREFLOP unopened: 380 spots, bets 37%, believed eq 0.46 vs real 0.48
- FLOP unopened: 2295 spots, bets 76%, believed eq 0.49 vs real 0.52
- TURN unopened: 1146 spots, bets 52%, believed eq 0.49 vs real 0.53
- RIVER unopened: 730 spots, bets 32%, believed eq 0.50 vs real 0.56
