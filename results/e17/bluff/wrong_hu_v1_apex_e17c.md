# Leak report heads-up vs v1, apex_e17c

300 matches, hero win rate 80.0%, 7693 hands dealt, 26272 decisions

## Chip flow (chips per 100 hands)

| | chips/100 |
|---|---:|
| hands we took to showdown | +3775 |
| hands without our showdown (we or they folded) | -1457 |
| total | +2318 |

| net chips per match from/to | chips |
|---|---:|
| v1 | +594.4 |

## Preflop, facing a raise

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 821 | 65% | 33% | 3% | 0.28 | 0.39 | 0.35 | +0.039 | 64% of folds | 41 | 16% of calls | 4 |
| v1 | 821 | 65% | 33% | 3% | 0.28 | 0.39 | 0.35 | +0.039 | 64% of folds | 41 | 16% of calls | 4 |

## Postflop, facing a bet

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 3001 | 68% | 28% | 3% | 0.29 | 0.37 | 0.26 | +0.109 | 11% of folds | 1325 | 41% of calls | 365 |
| v1 | 3001 | 68% | 28% | 3% | 0.29 | 0.37 | 0.26 | +0.109 | 11% of folds | 1325 | 41% of calls | 365 |

| street / price | n | fold | real eq of folded hands | price | bad folds |
|---|---:|---:|---:|---:|---:|
| FLOP 0.00-0.25 | 9 | 0% | 0.00 | 0.21 | 0% |
| FLOP 0.25-0.34 | 1402 | 65% | 0.15 | 0.29 | 9% |
| TURN 0.00-0.25 | 37 | 27% | 0.81 | 0.19 | 100% |
| TURN 0.25-0.34 | 787 | 71% | 0.16 | 0.30 | 11% |
| RIVER 0.00-0.25 | 48 | 52% | 0.36 | 0.18 | 40% |
| RIVER 0.25-0.34 | 718 | 74% | 0.08 | 0.30 | 10% |

## Our own postflop bets and raises (judged by the real cards)

| kind | per 100 hands | share of our bets | believed eq | real eq | hand won without showdown | mean hand result (chips) | heads-up: won without showdown |
|---|---:|---:|---:|---:|---:|---:|---:|
| bluff (real eq < 0.33) | 5.1 | 9% | 0.50 | 0.15 | 1% | -147 | 1% of 395 |
| thin / semi-bluff (0.33-0.50) | 1.4 | 3% | 0.53 | 0.43 | 8% | -18 | 8% of 109 |
| value (>= 0.50) | 49.9 | 88% | 0.79 | 0.88 | 33% | +151 | 33% of 3841 |

| our bets with real eq < 0.33 | n | believed eq | real eq | won without showdown | mean hand result |
|---|---:|---:|---:|---:|---:|
| deliberate bluff (believed eq < 0.33) | 141 | 0.19 | 0.16 | 2% | -49 |
| wrong bluff: thought it was close (0.33-0.50) | 17 | 0.39 | 0.22 | 0% | -43 |
| wrong bluff: thought it was value (>= 0.50) | 237 | 0.70 | 0.14 | 0% | -212 |

| heads-up bluff against | bluffs | he folded (we won without showdown) | mean hand result |
|---|---:|---:|---:|
| v1 | 395 | 1% | -147 |

- PREFLOP unopened: 3181 spots, bets 10%, believed eq 0.49 vs real 0.53
- FLOP unopened: 6193 spots, bets 34%, believed eq 0.51 vs real 0.55
- TURN unopened: 5126 spots, bets 23%, believed eq 0.51 vs real 0.57
- RIVER unopened: 4128 spots, bets 23%, believed eq 0.50 vs real 0.60
