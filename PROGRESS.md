# PROGRESS

Living log of the tournament poker AI project: the to-do list, every experiment
(including failures), and the results. Newest log entries are at the bottom.

**Currently working on:** Phase 1 — benchmark harness on the official engine.

## Goal

Maximize **tournament win rate** (probability of finishing a 6-player, 100-hand match with
the most chips) on the official `binaya07/ai-poker-server`, without modifying the server.

## To-do list

### Phase 0 — study and setup
- [x] Clone and read all branches of the 4 repositories (read-only, in `../external/`)
- [x] Read the official server (`master` @ `0382d60`): engine rules, WebSocket protocol, timeout, disconnect handling
- [x] Create this separate project repo, venv, `.gitignore`, `PROGRESS.md`
- [ ] Create private GitHub repo and push

### Phase 1 — measurement first
- [ ] `scripts/get_engine.py`: fetch the official engine pinned to `0382d60` (not redistributed: no license)
- [ ] Arena on the official engine: exact server semantics (timeout fallback, illegal-action fallback, match end)
- [ ] Adapters for every existing bot: team v1 Monte Carlo, Bot V2, RangeEV, 9 test strategies
- [ ] Metrics: tournament win rate, final chips, bust rate, bb/100, latency (mean/p99/max), illegal actions, timeouts
- [ ] Parallel tournament runner (20 cores), multiple seeds, duplicate seating
- [ ] Benchmark all existing bots before writing the new one

### Phase 2 — research
- [ ] Hugging Face: pretrained poker models and datasets (what exists, licenses, usefulness)
- [ ] Literature notes: CFR / MCCFR, Bayesian opponent modeling, game-tree search, RL — what fits this setting

### Phase 3 — fast core (prove each language choice with numbers)
- [ ] Hand evaluator: Python vs Rust vs C++ vs CUDA (correctness vs official engine + speed)
- [ ] Range-weighted Monte Carlo equity: Python vs Rust (multi-thread) vs CUDA
- [ ] Python bindings for the chosen core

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

(Filled in as experiments finish.)

## Failures and lessons

(Filled in as things go wrong.)

## Log
- 2026-12-02: Studied all branches of the 4 repos. Created this repo.
