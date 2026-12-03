# Leak report live table, call120

300 matches, hero win rate 20.7%, 19927 hands dealt, 26883 decisions

## Chip flow (chips per 100 hands)

| | chips/100 |
|---|---:|
| hands we took to showdown | +776 |
| hands without our showdown (we or they folded) | -469 |
| total | +307 |

| net chips per match from/to | chips |
|---|---:|
| v2 | -155.4 |
| gavin | -15.4 |
| maniac | +23.7 |
| nit | +98.5 |
| v1 | +252.8 |

## Preflop, facing a raise

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 8375 | 74% | 19% | 7% | 0.36 | 0.36 | 0.37 | -0.016 | 38% of folds | 891 | 12% of calls | 136 |
| gavin | 2328 | 78% | 18% | 4% | 0.33 | 0.35 | 0.36 | -0.006 | 46% of folds | 56 | 15% of calls | 7 |
| maniac | 1646 | 93% | 7% | 0% | 0.48 | 0.34 | 0.37 | -0.027 | 23% of folds | 730 | 24% of calls | 90 |
| nit | 590 | 82% | 10% | 8% | 0.35 | 0.30 | 0.25 | +0.053 | 15% of folds | 4 | 44% of calls | 10 |
| v1 | 122 | 57% | 38% | 6% | 0.29 | 0.40 | 0.35 | +0.048 | 41% of folds | 2 | 17% of calls | 1 |
| v2 | 3689 | 63% | 26% | 10% | 0.33 | 0.38 | 0.41 | -0.030 | 47% of folds | 98 | 8% of calls | 29 |

## Postflop, facing a bet

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 3164 | 71% | 22% | 7% | 0.27 | 0.30 | 0.45 | -0.155 | 48% of folds | 795 | 19% of calls | 149 |
| gavin | 1268 | 71% | 23% | 6% | 0.26 | 0.29 | 0.47 | -0.183 | 55% of folds | 294 | 13% of calls | 28 |
| nit | 45 | 62% | 27% | 11% | 0.28 | 0.35 | 0.31 | +0.037 | 11% of folds | 6 | 42% of calls | 1 |
| v1 | 381 | 69% | 23% | 7% | 0.29 | 0.30 | 0.27 | +0.032 | 9% of folds | 72 | 35% of calls | 28 |
| v2 | 1470 | 71% | 21% | 8% | 0.29 | 0.31 | 0.49 | -0.184 | 53% of folds | 423 | 19% of calls | 93 |

| street / price | n | fold | real eq of folded hands | price | bad folds |
|---|---:|---:|---:|---:|---:|
| FLOP 0.00-0.25 | 678 | 68% | 0.38 | 0.23 | 60% |
| FLOP 0.25-0.34 | 1640 | 71% | 0.36 | 0.29 | 46% |
| FLOP 0.34-1.00 | 133 | 88% | 0.22 | 0.41 | 20% |
| TURN 0.00-0.25 | 209 | 67% | 0.55 | 0.22 | 70% |
| TURN 0.25-0.34 | 323 | 73% | 0.43 | 0.28 | 48% |
| TURN 0.34-1.00 | 20 | 90% | 0.24 | 0.39 | 22% |
| RIVER 0.00-0.25 | 44 | 57% | 0.80 | 0.21 | 80% |
| RIVER 0.25-0.34 | 108 | 77% | 0.20 | 0.29 | 22% |
| RIVER 0.34-1.00 | 9 | 78% | 0.00 | 0.42 | 0% |

## Our own postflop bets and raises (judged by the real cards)

| kind | per 100 hands | share of our bets | believed eq | real eq | hand won without showdown | mean hand result (chips) | heads-up: won without showdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| bluff (real eq < 0.33) | 2.1 | 22% | 0.48 | 0.16 | 27% | -254 | 28% of 400 |
| thin / semi-bluff (0.33-0.50) | 0.4 | 4% | 0.54 | 0.41 | 41% | -13 | 40% of 72 |
| value (>= 0.50) | 7.3 | 75% | 0.76 | 0.86 | 57% | +272 | 59% of 1388 |

| heads-up bluff against | bluffs | he folded (we won without showdown) | mean hand result |
|---|---:|---:|---:|
| v2 | 181 | 33% | -287 |
| gavin | 172 | 31% | -204 |
| v1 | 44 | 0% | -348 |
| nit | 3 | 0% | -660 |

- PREFLOP unopened: 438 spots, bets 22%, believed eq 0.45 vs real 0.49
- FLOP unopened: 2788 spots, bets 41%, believed eq 0.50 vs real 0.50
- TURN unopened: 1012 spots, bets 34%, believed eq 0.51 vs real 0.54
- RIVER unopened: 598 spots, bets 36%, believed eq 0.51 vs real 0.55
