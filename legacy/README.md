# Vendored existing bots (unchanged)

Exact copies, used only as benchmark opponents and baselines. The original repositories
were not modified.

| Directory | Source | Commit | Contents |
|---|---|---|---|
| `v2/bot/` | `MatinEsmaeili00/poker-simulator`, branch `bot-v2-improvements` | `c50326c` | Bot V2 (opponent stats, ranges, EV) |
| `v2/testing/strategies/` | same | `c50326c` | team bot v1 frozen as `montecarlo_v1.py` + 9 test opponents |
| `v2/LICENSE` | same (team code, MIT © 2026 Matin Esmaeili) | | |
| `rangeev/rangeev/` | `MatinEsmaeili00/poker-range-ev-bot`, branch `main` | `65f8004` | RangeEV bot |

`montecarlo_v1.py` is identical in logic to `bot/decision.py` of `CSC4444GroupProject@main` (`1b4be6f`).
The arena adapters (`arena/legacy_bots.py`) call these bots the same way their WebSocket clients do.
