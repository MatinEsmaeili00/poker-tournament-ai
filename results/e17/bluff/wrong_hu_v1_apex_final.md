# Leak report heads-up vs v1, apex_final

300 matches, hero win rate 85.0%, 7704 hands dealt, 25796 decisions

## Chip flow (chips per 100 hands)

| | chips/100 |
|---|---:|
| hands we took to showdown | +4112 |
| hands without our showdown (we or they folded) | -1416 |
| total | +2696 |

| net chips per match from/to | chips |
|---|---:|
| v1 | +692.4 |

## Preflop, facing a raise

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 795 | 64% | 33% | 2% | 0.28 | 0.39 | 0.35 | +0.038 | 65% of folds | 36 | 17% of calls | 4 |
| v1 | 795 | 64% | 33% | 2% | 0.28 | 0.39 | 0.35 | +0.038 | 65% of folds | 36 | 17% of calls | 4 |

## Postflop, facing a bet

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 2824 | 79% | 18% | 3% | 0.29 | 0.29 | 0.26 | +0.035 | 14% of folds | 1415 | 25% of calls | 150 |
| v1 | 2824 | 79% | 18% | 3% | 0.29 | 0.29 | 0.26 | +0.035 | 14% of folds | 1415 | 25% of calls | 150 |

| street / price | n | fold | real eq of folded hands | price | bad folds |
|---|---:|---:|---:|---:|---:|
| FLOP 0.00-0.25 | 8 | 0% | 0.00 | 0.21 | 0% |
| FLOP 0.25-0.34 | 1387 | 77% | 0.17 | 0.29 | 14% |
| TURN 0.00-0.25 | 21 | 48% | 0.72 | 0.17 | 90% |
| TURN 0.25-0.34 | 690 | 82% | 0.17 | 0.30 | 14% |
| RIVER 0.00-0.25 | 34 | 38% | 0.58 | 0.19 | 62% |
| RIVER 0.25-0.34 | 684 | 84% | 0.10 | 0.30 | 11% |

## Our own postflop bets and raises (judged by the real cards)

| kind | per 100 hands | share of our bets | believed eq | real eq | hand won without showdown | mean hand result (chips) | heads-up: won without showdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| bluff (real eq < 0.33) | 5.7 | 10% | 0.52 | 0.15 | 2% | -94 | 2% of 441 |
| thin / semi-bluff (0.33-0.50) | 1.3 | 2% | 0.55 | 0.43 | 10% | +3 | 10% of 104 |
| value (>= 0.50) | 50.4 | 88% | 0.81 | 0.88 | 35% | +157 | 35% of 3879 |

| our bets with real eq < 0.33 | n | believed eq | real eq | won without showdown | mean hand result |
|---|---:|---:|---:|---:|---:|
| deliberate bluff (believed eq < 0.33) | 152 | 0.20 | 0.16 | 6% | -35 |
| wrong bluff: thought it was close (0.33-0.50) | 19 | 0.39 | 0.22 | 0% | -41 |
| wrong bluff: thought it was value (>= 0.50) | 270 | 0.70 | 0.14 | 0% | -132 |

| heads-up bluff against | bluffs | he folded (we won without showdown) | mean hand result |
|---|---:|---:|---:|
| v1 | 441 | 2% | -94 |

- PREFLOP unopened: 3213 spots, bets 10%, believed eq 0.49 vs real 0.53
- FLOP unopened: 6191 spots, bets 34%, believed eq 0.52 vs real 0.55
- TURN unopened: 4995 spots, bets 25%, believed eq 0.53 vs real 0.57
- RIVER unopened: 3950 spots, bets 25%, believed eq 0.54 vs real 0.61
