# Leak report training pool (15 types)

400 matches, hero win rate 55.0%, 28146 hands dealt, 44313 decisions

## Chip flow (chips per 100 hands)

| | chips/100 |
|---|---:|
| hands we took to showdown | +2250 |
| hands without our showdown (we or they folded) | -65 |
| total | +2185 |

| net chips per match from/to | chips |
|---|---:|
| v2 | -42.8 |
| maniac | +2.0 |
| gen_chart | +30.4 |
| gen_shove | +42.7 |
| rangeev | +51.2 |
| random_bot | +62.1 |
| stab_bot | +79.6 |
| nit | +82.3 |
| fold_bot | +104.1 |
| calling_station | +110.1 |
| mirror_tight | +142.9 |
| gen_eq | +173.1 |
| v1 | +176.7 |
| mirror_loose | +215.3 |
| mirror | +261.0 |

## Preflop, facing a raise

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 6854 | 76% | 19% | 6% | 0.37 | 0.36 | 0.38 | -0.012 | 35% of folds | 718 | 14% of calls | 305 |
| calling_station | 9 | 100% | 0% | 0% | 0.28 | 0.24 | 0.25 | -0.007 | 44% of folds | 2 | 0% of calls | 0 |
| gen_chart | 874 | 84% | 11% | 5% | 0.36 | 0.34 | 0.32 | +0.020 | 27% of folds | 10 | 22% of calls | 6 |
| gen_eq | 221 | 57% | 42% | 1% | 0.29 | 0.37 | 0.38 | -0.011 | 62% of folds | 4 | 13% of calls | 9 |
| gen_shove | 691 | 94% | 5% | 1% | 0.48 | 0.33 | 0.29 | +0.043 | 4% of folds | 20 | 70% of calls | 98 |
| maniac | 811 | 91% | 9% | 0% | 0.48 | 0.38 | 0.42 | -0.038 | 32% of folds | 455 | 27% of calls | 77 |
| mirror | 195 | 70% | 27% | 4% | 0.28 | 0.37 | 0.35 | +0.018 | 61% of folds | 4 | 19% of calls | 0 |
| mirror_loose | 219 | 67% | 30% | 3% | 0.28 | 0.38 | 0.39 | -0.010 | 69% of folds | 5 | 5% of calls | 0 |
| mirror_tight | 53 | 68% | 32% | 0% | 0.26 | 0.33 | 0.26 | +0.071 | 36% of folds | 1 | 35% of calls | 0 |
| nit | 366 | 87% | 10% | 4% | 0.33 | 0.32 | 0.26 | +0.062 | 21% of folds | 2 | 44% of calls | 2 |
| random_bot | 453 | 88% | 7% | 5% | 0.45 | 0.36 | 0.43 | -0.068 | 37% of folds | 151 | 15% of calls | 18 |
| rangeev | 1205 | 60% | 32% | 8% | 0.34 | 0.38 | 0.43 | -0.043 | 38% of folds | 30 | 5% of calls | 89 |
| stab_bot | 55 | 73% | 27% | 0% | 0.23 | 0.34 | 0.45 | -0.105 | 88% of folds | 2 | 7% of calls | 0 |
| v1 | 146 | 73% | 23% | 5% | 0.28 | 0.37 | 0.35 | +0.018 | 58% of folds | 3 | 15% of calls | 0 |
| v2 | 1556 | 66% | 22% | 12% | 0.33 | 0.37 | 0.40 | -0.025 | 47% of folds | 31 | 11% of calls | 6 |

## Postflop, facing a bet

| bettor | n | fold | call | raise | price | believed eq | real eq | bias | bad folds | chips given up by folds /100h | bad calls | chips lost by calls /100h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 3691 | 74% | 20% | 6% | 0.30 | 0.30 | 0.36 | -0.056 | 27% of folds | 809 | 22% of calls | 168 |
| calling_station | 5 | 80% | 20% | 0% | 0.23 | 0.16 | 0.17 | -0.017 | 0% of folds | 0 | 0% of calls | 0 |
| gen_chart | 223 | 76% | 19% | 5% | 0.28 | 0.28 | 0.29 | -0.009 | 24% of folds | 31 | 36% of calls | 19 |
| gen_eq | 397 | 82% | 15% | 3% | 0.34 | 0.26 | 0.28 | -0.021 | 20% of folds | 47 | 17% of calls | 27 |
| gen_shove | 8 | 100% | 0% | 0% | 0.46 | 0.44 | 0.21 | +0.225 | 12% of folds | 1 | 0% of calls | 0 |
| mirror | 562 | 77% | 19% | 5% | 0.29 | 0.27 | 0.25 | +0.019 | 12% of folds | 53 | 28% of calls | 14 |
| mirror_loose | 436 | 72% | 21% | 7% | 0.29 | 0.32 | 0.33 | -0.015 | 20% of folds | 77 | 27% of calls | 16 |
| mirror_tight | 305 | 77% | 18% | 4% | 0.29 | 0.24 | 0.20 | +0.042 | 6% of folds | 29 | 34% of calls | 9 |
| nit | 54 | 63% | 31% | 6% | 0.28 | 0.32 | 0.23 | +0.092 | 15% of folds | 7 | 59% of calls | 3 |
| random_bot | 206 | 87% | 10% | 3% | 0.43 | 0.31 | 0.48 | -0.166 | 45% of folds | 176 | 0% of calls | 0 |
| rangeev | 341 | 69% | 24% | 7% | 0.31 | 0.37 | 0.57 | -0.196 | 57% of folds | 132 | 14% of calls | 36 |
| stab_bot | 11 | 91% | 9% | 0% | 0.25 | 0.33 | 0.74 | -0.410 | 90% of folds | 3 | 0% of calls | 0 |
| v1 | 501 | 71% | 23% | 6% | 0.29 | 0.31 | 0.31 | -0.001 | 15% of folds | 122 | 21% of calls | 22 |
| v2 | 642 | 65% | 24% | 11% | 0.28 | 0.33 | 0.50 | -0.177 | 51% of folds | 130 | 10% of calls | 22 |

| street / price | n | fold | real eq of folded hands | price | bad folds |
|---|---:|---:|---:|---:|---:|
| FLOP 0.00-0.25 | 71 | 58% | 0.14 | 0.19 | 20% |
| FLOP 0.25-0.34 | 1946 | 70% | 0.26 | 0.29 | 31% |
| FLOP 0.34-1.00 | 269 | 91% | 0.32 | 0.46 | 30% |
| TURN 0.00-0.25 | 53 | 36% | 0.22 | 0.19 | 32% |
| TURN 0.25-0.34 | 695 | 76% | 0.29 | 0.29 | 30% |
| TURN 0.34-1.00 | 91 | 88% | 0.26 | 0.44 | 24% |
| RIVER 0.00-0.25 | 41 | 39% | 0.31 | 0.16 | 31% |
| RIVER 0.25-0.34 | 474 | 81% | 0.11 | 0.29 | 11% |
| RIVER 0.34-1.00 | 51 | 92% | 0.11 | 0.45 | 13% |

- PREFLOP unopened: 2750 spots, bets 11%, believed eq 0.45 vs real 0.50
- FLOP unopened: 6225 spots, bets 38%, believed eq 0.49 vs real 0.52
- TURN unopened: 4412 spots, bets 27%, believed eq 0.50 vs real 0.54
- RIVER unopened: 3459 spots, bets 25%, believed eq 0.50 vs real 0.55
