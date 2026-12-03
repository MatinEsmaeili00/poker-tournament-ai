# Leak report live table, apex_final

300 matches, hero win rate 25.7%, 20255 hands dealt, 27920 decisions

## Chip flow (chips per 100 hands)

| | chips/100 |
|---|---:|
| hands we took to showdown | +1004 |
| hands without our showdown (we or they folded) | -487 |
| total | +517 |

| net chips per match from/to | chips |
|---|---:|
| v2 | -69.7 |
| gavin | -49.7 |
| nit | +78.5 |
| maniac | +136.7 |
| v1 | +253.2 |

## Preflop, facing a raise

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 8425 | 76% | 17% | 7% | 0.37 | 0.36 | 0.38 | -0.022 | 39% of folds | 1225 | 13% of calls | 87 |
| gavin | 2221 | 77% | 16% | 7% | 0.34 | 0.35 | 0.37 | -0.021 | 49% of folds | 80 | 14% of calls | 10 |
| maniac | 1947 | 92% | 7% | 0% | 0.48 | 0.36 | 0.39 | -0.032 | 26% of folds | 1025 | 18% of calls | 62 |
| nit | 575 | 84% | 9% | 7% | 0.34 | 0.31 | 0.26 | +0.053 | 20% of folds | 5 | 42% of calls | 4 |
| v1 | 143 | 63% | 34% | 3% | 0.28 | 0.38 | 0.35 | +0.024 | 59% of folds | 7 | 16% of calls | 1 |
| v2 | 3539 | 66% | 24% | 10% | 0.33 | 0.37 | 0.40 | -0.030 | 45% of folds | 108 | 10% of calls | 11 |

## Postflop, facing a bet

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 3210 | 70% | 22% | 8% | 0.28 | 0.30 | 0.44 | -0.135 | 42% of folds | 803 | 19% of calls | 129 |
| gavin | 979 | 71% | 22% | 7% | 0.26 | 0.29 | 0.45 | -0.164 | 53% of folds | 253 | 19% of calls | 29 |
| nit | 57 | 65% | 28% | 7% | 0.29 | 0.32 | 0.24 | +0.077 | 5% of folds | 1 | 50% of calls | 3 |
| v1 | 580 | 76% | 20% | 4% | 0.29 | 0.28 | 0.26 | +0.017 | 13% of folds | 98 | 25% of calls | 36 |
| v2 | 1594 | 68% | 21% | 10% | 0.28 | 0.32 | 0.50 | -0.179 | 49% of folds | 451 | 16% of calls | 62 |

| street / price | n | fold | real eq of folded hands | price | bad folds |
|---|---:|---:|---:|---:|---:|
| FLOP 0.00-0.25 | 572 | 64% | 0.39 | 0.23 | 63% |
| FLOP 0.25-0.34 | 1718 | 70% | 0.32 | 0.29 | 38% |
| FLOP 0.34-1.00 | 112 | 83% | 0.17 | 0.41 | 12% |
| TURN 0.00-0.25 | 182 | 74% | 0.50 | 0.23 | 63% |
| TURN 0.25-0.34 | 411 | 73% | 0.36 | 0.28 | 39% |
| TURN 0.34-1.00 | 23 | 91% | 0.20 | 0.41 | 14% |
| RIVER 0.00-0.25 | 30 | 83% | 0.62 | 0.21 | 64% |
| RIVER 0.25-0.34 | 152 | 76% | 0.27 | 0.29 | 30% |
| RIVER 0.34-1.00 | 10 | 80% | 0.12 | 0.42 | 12% |

## Our own postflop bets and raises (judged by the real cards)

| kind | per 100 hands | share of our bets | believed eq | real eq | hand won without showdown | mean hand result (chips) | heads-up: won without showdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| bluff (real eq < 0.33) | 3.1 | 25% | 0.42 | 0.16 | 24% | -200 | 24% of 609 |
| thin / semi-bluff (0.33-0.50) | 0.6 | 5% | 0.48 | 0.42 | 39% | +0 | 40% of 125 |
| value (>= 0.50) | 8.8 | 70% | 0.74 | 0.85 | 58% | +251 | 59% of 1735 |

| our bets with real eq < 0.33 | n | believed eq | real eq | won without showdown | mean hand result |
|---|---:|---:|---:|---:|---:|
| deliberate bluff (believed eq < 0.33) | 295 | 0.20 | 0.16 | 35% | -155 |
| wrong bluff: thought it was close (0.33-0.50) | 85 | 0.40 | 0.17 | 22% | -145 |
| wrong bluff: thought it was value (>= 0.50) | 252 | 0.67 | 0.15 | 10% | -272 |

| heads-up bluff against | bluffs | he folded (we won without showdown) | mean hand result |
|---|---:|---:|---:|
| v2 | 260 | 32% | -125 |
| gavin | 258 | 22% | -230 |
| v1 | 82 | 4% | -320 |
| nit | 9 | 33% | -328 |

- PREFLOP unopened: 553 spots, bets 18%, believed eq 0.46 vs real 0.50
- FLOP unopened: 3014 spots, bets 52%, believed eq 0.50 vs real 0.51
- TURN unopened: 1325 spots, bets 35%, believed eq 0.51 vs real 0.53
- RIVER unopened: 842 spots, bets 31%, believed eq 0.51 vs real 0.55
