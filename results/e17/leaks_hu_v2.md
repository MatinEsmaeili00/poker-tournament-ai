# Leak report heads-up vs v2

400 matches, hero win rate 18.8%, 15728 hands dealt, 27855 decisions

## Chip flow (chips per 100 hands)

| | chips/100 |
|---|---:|
| hands we took to showdown | +442 |
| hands without our showdown (we or they folded) | -2064 |
| total | -1622 |

| net chips per match from/to | chips |
|---|---:|
| v2 | -637.9 |

## Preflop, facing a raise

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 11310 | 68% | 28% | 4% | 0.35 | 0.43 | 0.48 | -0.044 | 66% of folds | 704 | 9% of calls | 43 |
| v2 | 11310 | 68% | 28% | 4% | 0.35 | 0.43 | 0.48 | -0.044 | 66% of folds | 704 | 9% of calls | 43 |

## Postflop, facing a bet

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 4993 | 68% | 26% | 6% | 0.27 | 0.34 | 0.52 | -0.171 | 54% of folds | 2167 | 16% of calls | 125 |
| v2 | 4993 | 68% | 26% | 6% | 0.27 | 0.34 | 0.52 | -0.171 | 54% of folds | 2167 | 16% of calls | 125 |

| street / price | n | fold | real eq of folded hands | price | bad folds |
|---|---:|---:|---:|---:|---:|
| FLOP 0.00-0.25 | 15 | 27% | 0.34 | 0.16 | 50% |
| FLOP 0.25-0.34 | 3760 | 68% | 0.39 | 0.28 | 52% |
| FLOP 0.34-1.00 | 36 | 58% | 0.45 | 0.36 | 52% |
| TURN 0.00-0.25 | 24 | 46% | 0.51 | 0.16 | 64% |
| TURN 0.25-0.34 | 950 | 69% | 0.53 | 0.27 | 63% |
| TURN 0.34-1.00 | 30 | 70% | 0.30 | 0.36 | 33% |
| RIVER 0.00-0.25 | 6 | 67% | 0.50 | 0.17 | 50% |
| RIVER 0.25-0.34 | 167 | 72% | 0.69 | 0.26 | 70% |
| RIVER 0.34-1.00 | 5 | 100% | 0.20 | 0.34 | 20% |

- PREFLOP unopened: 4 spots, bets 100%, believed eq 0.55 vs real 0.64
- FLOP unopened: 3157 spots, bets 78%, believed eq 0.58 vs real 0.57
- TURN unopened: 556 spots, bets 46%, believed eq 0.54 vs real 0.49
- RIVER unopened: 113 spots, bets 25%, believed eq 0.58 vs real 0.56
