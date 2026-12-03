# Leak report heads-up vs gavin

400 matches, hero win rate 24.0%, 22377 hands dealt, 33439 decisions

## Chip flow (chips per 100 hands)

| | chips/100 |
|---|---:|
| hands we took to showdown | +207 |
| hands without our showdown (we or they folded) | -530 |
| total | -323 |

| net chips per match from/to | chips |
|---|---:|
| gavin | -180.6 |

## Preflop, facing a raise

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 6326 | 63% | 33% | 4% | 0.32 | 0.42 | 0.43 | -0.011 | 68% of folds | 162 | 11% of calls | 10 |
| gavin | 6326 | 63% | 33% | 4% | 0.32 | 0.42 | 0.43 | -0.011 | 68% of folds | 162 | 11% of calls | 10 |

## Postflop, facing a bet

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 7938 | 63% | 27% | 10% | 0.25 | 0.33 | 0.51 | -0.178 | 56% of folds | 1278 | 14% of calls | 82 |
| gavin | 7938 | 63% | 27% | 10% | 0.25 | 0.33 | 0.51 | -0.178 | 56% of folds | 1278 | 14% of calls | 82 |

| street / price | n | fold | real eq of folded hands | price | bad folds |
|---|---:|---:|---:|---:|---:|
| FLOP 0.00-0.25 | 2736 | 55% | 0.42 | 0.23 | 64% |
| FLOP 0.25-0.34 | 2685 | 65% | 0.38 | 0.25 | 57% |
| FLOP 0.34-1.00 | 498 | 89% | 0.16 | 0.42 | 12% |
| TURN 0.00-0.25 | 1566 | 65% | 0.53 | 0.22 | 65% |
| TURN 0.25-0.34 | 47 | 74% | 0.26 | 0.29 | 29% |
| TURN 0.34-1.00 | 91 | 89% | 0.08 | 0.42 | 2% |
| RIVER 0.00-0.25 | 256 | 69% | 0.77 | 0.21 | 79% |
| RIVER 0.25-0.34 | 15 | 67% | 0.15 | 0.30 | 30% |
| RIVER 0.34-1.00 | 44 | 95% | 0.04 | 0.43 | 5% |

- PREFLOP unopened: 1355 spots, bets 31%, believed eq 0.49 vs real 0.56
- FLOP unopened: 4126 spots, bets 70%, believed eq 0.53 vs real 0.52
- TURN unopened: 1543 spots, bets 51%, believed eq 0.52 vs real 0.50
- RIVER unopened: 1046 spots, bets 34%, believed eq 0.54 vs real 0.49
