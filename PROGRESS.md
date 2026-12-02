# PROGRESS

Living log of the tournament poker AI project: the to-do list, every experiment
(including failures), and the results. Newest log entries are at the bottom.

**Currently working on:** Phase 4 — new bot (Apex) A/B tests against the existing bots.

## Goal

Maximize **tournament win rate** (probability of finishing a 6-player, 100-hand match with
the most chips) on the official `binaya07/ai-poker-server`, without modifying the server.

## To-do list

### Phase 0 — study and setup
- [x] Clone and read all branches of the 4 repositories (read-only, in `../external/`)
- [x] Read the official server (`master` @ `0382d60`): engine rules, WebSocket protocol, timeout, disconnect handling
- [x] Create this separate project repo, venv, `.gitignore`, `PROGRESS.md`
- [x] Create private GitHub repo and push (`MatinEsmaeili00/poker-tournament-ai`, private)

### Phase 1 — measurement first
- [x] `scripts/get_engine.py`: fetch the official engine pinned to `0382d60` (not redistributed: no license)
- [x] Arena on the official engine: exact server semantics (timeout fallback, illegal-action fallback, match end)
- [x] Adapters for every existing bot: team v1 Monte Carlo, Bot V2, RangeEV, 9 test strategies
- [x] Metrics: tournament win rate, final chips, bust rate, bb/100, latency (mean/p99/max), illegal actions, timeouts
- [x] Parallel tournament runner (20 cores), multiple seeds, hero seat rotation, common random numbers
- [x] Benchmark all existing bots before writing the new one (E1)

### Phase 2 — research
- [x] Hugging Face: pretrained poker models and datasets (what exists, licenses, usefulness) → `docs/HF_RESEARCH.md`
- [ ] Literature notes: CFR / MCCFR, Bayesian opponent modeling, game-tree search, RL — what fits this setting

### Phase 3 — fast core (prove each language choice with numbers)
- [x] Hand evaluator: Python vs Rust vs C++ vs CUDA (correctness vs official engine + speed) (E2)
- [x] Range-weighted Monte Carlo equity: Python vs Rust (multi-thread) vs CUDA (E2)
- [x] Python bindings for the chosen core (`apex_core`, PyO3 + maturin)

### Phase 4 — the new bot
- [ ] Robust WebSocket client: never crash, never disconnect, decision deadline + safe fallback
- [ ] Action tracker + Bayesian opponent model (from RangeEV/V2) on the fast core
- [ ] Tournament-aware utility (match stage, chip position) instead of raw chip EV
- [ ] Simulation-based search (rollouts with opponent models) vs one-step EV — keep only if it wins
- [ ] Short-stack push/fold equilibrium via CFR — keep only if it wins

### Phase 5 — learning and training
- [ ] Recorded match data loader (format documented) + opponent prior fitting
- [ ] Hugging Face data experiment (keep only if it helps against held-out opponents)
- [ ] New opponent generator (parametric families) with a held-out test set
- [ ] Parallel self-play / tournament training of bot parameters
- [ ] Final evaluation: unseen opponents, many seeds, confidence intervals

### Phase 6 — release
- [ ] Live test on the real official server over WebSockets (latency, illegal actions, timeouts, reconnect)
- [ ] Docs: README (build + run), ALGORITHMS.md, results

## Experiments and results

All tournament numbers: official engine (`0382d60`), 6 players, 1000 chips, 10/20, 100 hands,
win rate = share of matches finished with the most chips (ties split), ± = 95% CI.

### E1 — Baseline: every existing bot (royale, 6,000 matches, 493k hands)

Each match seats 6 of the 12 existing bots at random. `results/baseline/b1_royale.*`

| bot | matches | **win rate** | mean chips | bust | mean rank | bb/100 | ms mean/p99/max | illegal |
|---|---|---|---|---|---|---|---|---|
| **V2** | 3045 | **45.4% ± 1.8%** | 2566 | 52% | 2.78 | +158.1 | 15.9/42/98 | 0 |
| nit | 3051 | 32.3% ± 1.7% | 1817 | 48% | 2.80 | +60.6 | 7.5/18/66 | 23 |
| RangeEV | 3021 | 26.1% ± 1.6% | 1537 | 73% | 3.49 | +80.2 | 3.0/9/40 | 0 |
| mirror_tight | 2935 | 20.4% ± 1.5% | 1126 | 75% | 3.57 | +15.5 | 7.1/17/64 | 11 |
| v1 (team Monte Carlo) | 2934 | 19.0% ± 1.4% | 1045 | 79% | 3.66 | +6.7 | 11.7/28/78 | 20 |
| mirror | 2920 | 18.0% ± 1.4% | 983 | 80% | 3.70 | −2.6 | 7.2/17/64 | 17 |
| mirror_loose | 3010 | 16.5% ± 1.3% | 932 | 82% | 3.76 | −12.2 | 7.1/17/58 | 24 |
| maniac | 2986 | 12.7% ± 1.2% | 758 | 87% | 3.95 | −82.6 | 0.0 | 565 |
| random_bot | 3035 | 6.3% ± 0.9% | 355 | 93% | 4.15 | −190.8 | 0.0 | 1643 |
| calling_station | 2984 | 1.7% ± 0.5% | 113 | 96% | 4.26 | −353.0 | 0.0 | 0 |
| stab_bot | 3080 | 1.5% ± 0.4% | 395 | 44% | 3.19 | −37.1 | 0.0 | 0 |
| fold_bot | 2999 | 0.0% | 352 | 17% | 2.72 | −33.4 | 0.0 | 0 |

Findings:
1. **V2 is the strongest existing bot on the real objective** (45% wins vs 16.7% for an average seat).
2. **Chip EV is not tournament EV.** RangeEV earns more per hand than nit (+80 vs +61 bb/100) but
   wins fewer matches (26% vs 32%) because it busts far more often (73% vs 48%). A bot that maximizes
   chips per decision takes too many all-in coin flips for a winner-take-all, 100-hand format.
3. Matches average 82 hands: many end early because one player collects all the chips.
4. Every threshold bot sharing the team's `state.py` sends illegal raises after a short all-in
   ("A short all-in did not reopen raising"); on the live server each becomes a 5 s wait + fold.
5. Timeouts: none. Slowest existing bot decision 98 ms (V2).

### E2 — Language comparison (same algorithm, same 10M hands; `bench/languages.py`)

All four implementations return **bit-identical scores on all 10M hands**, and match the official
engine exactly (45k hands in `tests/test_core.py`, 20k more here).

| workload | implementation | result |
|---|---|---|
| 7-card evaluation | Python, official engine (21 subsets) | 0.012 M hands/s |
| | Python, treys (team bots) | 0.165 M hands/s |
| | Python, RangeEV lookup tables | 0.88 M hands/s |
| | Rust, 1 thread (`-C target-cpu=native`) | **92.7 M hands/s (10.8 ns)** |
| | C++, 1 thread (`-O3 -march=native`) | 76.4 M hands/s (13.1 ns) |
| | C++, 20 threads (OpenMP) | 650 M hands/s |
| | CUDA GB10, kernel only / incl. host transfers | **16,875** / 603 M hands/s |
| one decision: AA vs 5 random, 100k trials | Python treys (v1) | 3,541 ms |
| | Python RangeEV weighted sampler | 600 ms |
| | Rust weighted sampler, 1 / 8 threads | 26.5 / 6.8 ms (50 / 5 ms native build) |
| | CUDA, end-to-end incl. launch | **0.14 ms** |
| bulk Monte Carlo (AA vs 5) | C++ 20 threads | 119 M trials/s |
| | CUDA | **1,894 M trials/s** |

Decisions: **Rust for the bot's per-decision work** (a decision needs 2k–10k samples ≈ 0.2–1 ms in Rust;
the GPU's 0.14 ms is not a meaningful gain and adds a CUDA runtime dependency to the live bot).
**CUDA for bulk offline computation** (equity tables, solver inputs) where it is 16× faster than all
20 CPU cores. C++ offers no advantage over Rust here. Python only orchestrates.

## Failures and lessons

- **uint32 overflow in the first Apex build** (`np.where(cont, opp_scores, -1)`): every decision raised,
  and the bot silently played the safe fallback (check/fold). The arena showed 0 errors because the
  exception was caught inside the bot. Lesson: the bot now records the exception in `last_info`, and
  a test asserts that decisions do not hit the fallback path.
- First Rust/C++ comparison was unfair (C++ had `-march=native`, Rust did not): Rust looked 30% slower;
  with equal flags it is 20% faster. Lesson: compare languages with equal optimization flags.

## Log
- 2026-12-02: Studied all branches of the 4 repos. Created this repo.
- 2026-12-02: Arena on the official engine + legacy adapters (16 tests). E1 baseline royale.
- 2026-12-02: Rust core (`apex_core`), C++ and CUDA ports, E2 language benchmark. HF survey.
- 2026-12-02: Apex bot v0 (RangeEV port on Rust core + showdown noise learning) running in the arena.
