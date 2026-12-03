# Leak report live table, base

300 matches, hero win rate 24.3%, 20107 hands dealt, 28170 decisions

## Chip flow (chips per 100 hands)

| | chips/100 |
|---|---:|
| hands we took to showdown | +914 |
| hands without our showdown (we or they folded) | -500 |
| total | +413 |

| net chips per match from/to | chips |
|---|---:|
| v2 | -146.6 |
| gavin | -8.6 |
| maniac | +42.3 |
| nit | +102.0 |
| v1 | +288.0 |

## Preflop, facing a raise

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 8653 | 74% | 19% | 8% | 0.36 | 0.36 | 0.37 | -0.018 | 38% of folds | 1047 | 13% of calls | 133 |
| gavin | 2439 | 76% | 17% | 7% | 0.34 | 0.35 | 0.36 | -0.015 | 45% of folds | 82 | 18% of calls | 9 |
| maniac | 1694 | 92% | 8% | 0% | 0.48 | 0.35 | 0.38 | -0.029 | 24% of folds | 855 | 23% of calls | 91 |
| nit | 614 | 84% | 8% | 7% | 0.34 | 0.30 | 0.25 | +0.050 | 15% of folds | 4 | 42% of calls | 3 |
| v1 | 134 | 58% | 40% | 1% | 0.29 | 0.39 | 0.34 | +0.049 | 40% of folds | 2 | 22% of calls | 1 |
| v2 | 3772 | 63% | 26% | 11% | 0.33 | 0.37 | 0.40 | -0.029 | 47% of folds | 105 | 8% of calls | 31 |

## Postflop, facing a bet

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 3304 | 69% | 22% | 9% | 0.28 | 0.30 | 0.44 | -0.132 | 44% of folds | 843 | 21% of calls | 236 |
| gavin | 1053 | 70% | 22% | 7% | 0.26 | 0.29 | 0.44 | -0.150 | 50% of folds | 232 | 16% of calls | 40 |
| nit | 49 | 65% | 24% | 10% | 0.28 | 0.34 | 0.28 | +0.058 | 16% of folds | 2 | 42% of calls | 2 |
| v1 | 484 | 73% | 22% | 5% | 0.29 | 0.28 | 0.24 | +0.039 | 6% of folds | 57 | 30% of calls | 26 |
| v2 | 1718 | 67% | 22% | 10% | 0.28 | 0.32 | 0.49 | -0.175 | 51% of folds | 552 | 20% of calls | 169 |

| street / price | n | fold | real eq of folded hands | price | bad folds |
|---|---:|---:|---:|---:|---:|
| FLOP 0.00-0.25 | 629 | 65% | 0.39 | 0.23 | 61% |
| FLOP 0.25-0.34 | 1776 | 69% | 0.35 | 0.29 | 43% |
| FLOP 0.34-1.00 | 132 | 74% | 0.20 | 0.40 | 18% |
| TURN 0.00-0.25 | 169 | 67% | 0.44 | 0.22 | 57% |
| TURN 0.25-0.34 | 390 | 70% | 0.36 | 0.28 | 39% |
| TURN 0.34-1.00 | 24 | 79% | 0.19 | 0.40 | 16% |
| RIVER 0.00-0.25 | 26 | 65% | 0.56 | 0.20 | 59% |
| RIVER 0.25-0.34 | 149 | 84% | 0.19 | 0.29 | 19% |
| RIVER 0.34-1.00 | 9 | 78% | 0.00 | 0.42 | 0% |

## Our own postflop bets and raises (judged by the real cards)

| kind | per 100 hands | share of our bets | believed eq | real eq | hand won without showdown | mean hand result (chips) | heads-up: won without showdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| bluff (real eq < 0.33) | 3.2 | 24% | 0.41 | 0.17 | 28% | -260 | 29% of 624 |
| thin / semi-bluff (0.33-0.50) | 0.8 | 6% | 0.49 | 0.42 | 42% | +28 | 43% of 154 |
| value (>= 0.50) | 9.3 | 70% | 0.74 | 0.85 | 56% | +269 | 57% of 1813 |

| heads-up bluff against | bluffs | he folded (we won without showdown) | mean hand result |
|---|---:|---:|---:|
| v2 | 309 | 39% | -234 |
| gavin | 251 | 23% | -277 |
| v1 | 59 | 0% | -284 |
| nit | 5 | 20% | -509 |

- PREFLOP unopened: 478 spots, bets 22%, believed eq 0.46 vs real 0.49
- FLOP unopened: 3114 spots, bets 54%, believed eq 0.51 vs real 0.52
- TURN unopened: 1263 spots, bets 39%, believed eq 0.52 vs real 0.55
- RIVER unopened: 778 spots, bets 30%, believed eq 0.53 vs real 0.56
