# poker-tournament-ai

A tournament-focused No-Limit Texas Hold'em bot ("**Apex**") for the LSU CSC 4444 AI poker
tournament, built for the official server
[`binaya07/ai-poker-server`](https://github.com/binaya07/ai-poker-server) and compatible with it
**without any server change**.

The objective is **tournament win rate** — the probability of finishing a 6-player, 100-hand
match with the most chips — not chips per hand. Every design choice is backed by a benchmark in
[`PROGRESS.md`](PROGRESS.md) (to-do list, all experiments including failures, results).

| Document | Contents |
|---|---|
| [`PROGRESS.md`](PROGRESS.md) | To-do list, experiments E1…, failures and lessons, log |
| [`docs/ALGORITHMS.md`](docs/ALGORITHMS.md) | How the bot works, step by step |
| [`docs/LEARNING.md`](docs/LEARNING.md) | How it learns: opponents, its own results, training, Hugging Face |
| [`docs/STUDY.md`](docs/STUDY.md) | Analysis of the 4 existing repositories and the server rules |
| [`docs/RESEARCH_NOTES.md`](docs/RESEARCH_NOTES.md) | CFR/MCCFR, Bayesian modeling, search, RL: what fits this game |
| [`docs/HF_RESEARCH.md`](docs/HF_RESEARCH.md) | Hugging Face datasets/models survey and what we use |
| [`docs/RUNNING.md`](docs/RUNNING.md) | Every command: build, test, benchmark, train, play live |

## Results

Tournament win rate = share of 6-player, 100-hand matches finished with the most chips (16.7% is an
average seat). Official engine; every hero plays identical matches; ± = 95% CI.

**Final validation** (1,200 matches per field, seeds 9001+, never used for development or tuning;
`held-out` = opponent families never used in development or training; `series` = 5 consecutive
matches vs the same bots). Apex = the current bot (`models/final_config.json`, with the table-adaptive
risk attitude of E15); Apex E10 = the previous version with a fixed risk attitude:

| field | **Apex** | Apex E10 | V2 | RangeEV | team v1 | Apex − V2 (paired) |
|---|---|---|---|---|---|---|
| held-out families | **52.1%** | 46.2% | 39.8% | 25.8% | 18.3% | +12.2 ± 3.4 pp |
| existing bots | **49.9%** | 48.1% | 44.4% | 25.8% | 20.3% | +5.5 ± 3.6 pp |
| mixed (19 opponent types) | **47.9%** | 46.8% | 40.5% | 25.8% | 18.2% | +7.5 ± 3.6 pp |
| 5-match series | **51.8%** | 51.2% | 40.4% | 24.2% | 16.8% | +11.4 ± 3.6 pp |

Apex: 0 illegal actions, 0 timeouts, 0 errors; 11 ms mean / 25 ms p99 per decision (limit 5 s).
Real-server live test: see PROGRESS.md (0 rejected actions, 0 timeouts).

How it got there (standard pool, 2,400 paired matches per row):

| step | win rate |
|---|---|
| RangeEV ported to the Rust core (Apex v0) | 28.4% |
| + all-in only when short (E4) | 32.7% |
| + range semantics fixed: absolute preflop, adaptive cut, no η (E7) | 42.6% |
| + re-raised situations with data-fitted priors (E8) | 44.1% |
| + CMA-ES-trained parameters (E10) | 47.0% |
| + trained tournament utility (E10) | 49.6% (V2: 43.6%) |
| + risk attitude adapted to the table read, trained on 15 opponent types (E15) | **50.9%** (+1.4 ± 1.1 vs E10) |

The adaptive risk attitude matters most at soft tables: vs 5 calling stations 80% → 96.5%, vs 5
passive bots (never trained against) 69% → 81.5%; at tough tables it plays exactly like E10.

**The CSC 4444 class table** (the challenger, V2, v1, nit, maniac; E17). The live bot wins about 24%
there (16.7% = an average seat). The challenger and V2 bet almost any hand, and Apex read their bets as
strength. A bluff read (how often a player bets → how much his bet means) lifts the class table to
27.7–29.8% and heads-up against the challenger from 27–28% to 42–44% and against V2 from 16–17% to 42–44%.
It is not adopted: pre-registered validations found small losses against honest bettors heads-up (v1,
nit), and in one version against unseen bot families. Bluffing more or less both lose (−3.8 to −9.1 pp).
Every live game is now recorded and reviewed automatically (`logs/games-ID.jsonl`, `logs/reviews/`).

Measured and rejected: CFR+ push/fold equilibrium (−2.9 pp), Hugging Face priors from humans/Pluribus
(−7.8 pp) and from a Hugging Face bot table (−3.3 pp), more Monte Carlo samples (±0), uniform risk
aversion (±0), learning from our own match results across matches (±0). How the bot learns, and the
Hugging Face answer: [`docs/LEARNING.md`](docs/LEARNING.md). Details: [`PROGRESS.md`](PROGRESS.md).

## Architecture

```
                 official server (unchanged) ── WebSocket ──┐
                                                            │
apex/client.py   asyncio client: join, every state → bot, decision in a worker thread,
                 3 s hard budget + safe fallback, JSONL logs, model persistence
apex/bot.py      ApexBot: tracker → ranges → Monte Carlo showdowns → EV per action → legal action
apex/tracker.py  rebuilds every opponent action from state diffs; Bayes range updates
apex/opponents.py Beta frequencies, Bayesian logistic P(continue|price), showdown noise posterior
apex/decision.py per-sample fold-equity EV over many bet sizes (vectorized)
apex/tournament.py P(finish first) "Gaussian race" utility (E4, E10)
apex/adaptive.py  table read from the opponent models -> risk attitude for this table (E15)
core/ (Rust)     apex_core: 10.8 ns 7-card evaluator, range-weighted Monte Carlo, strength tables
native/ (C++/CUDA) same evaluator for benchmarks; GPU heads-up equity matrix for CFR
arena/           the official engine (downloaded) driven exactly like server.py; legacy + generated bots
train/           priors from recorded matches, utility fitting, CMA-ES tournament training, push/fold CFR+,
                 risk-attitude training (fit_mu, tune_mu), Hugging Face converters, review of learned models
live/            real server + real WebSocket bots end-to-end harness
```

## Quick start

Requirements: Linux/macOS, Python ≥ 3.11, Rust (stable), git. Optional: CUDA 12+ (only for the
GPU benchmarks/equity matrix), g++ (C++ benchmark).

```bash
git clone https://github.com/MatinEsmaeili00/poker-tournament-ai.git
cd poker-tournament-ai
python3 -m venv .venv
.venv/bin/pip install numpy "websockets>=13" "fastapi==0.115.0" "uvicorn[standard]==0.30.6" pytest maturin treys cma
.venv/bin/maturin develop --release -m core/Cargo.toml     # builds the Rust core (apex_core)
.venv/bin/python scripts/get_engine.py                     # official server, pinned + verified
.venv/bin/python -m pytest                                 # all tests
```

### Play in the tournament

```bash
.venv/bin/python -m apex --player-id YOUR-ID --name "Your Team" --url ws://SERVER_HOST:8000/ws
```

The bot joins, waits for the instructor to start, plays every hand, survives match restarts,
and keeps learning about opponents across matches (`models/opponents.json`; see what it learned with
`python -m train.review models/opponents.json`). Logs of every
message are written to `logs/` (they are also the input format for learning from recorded data:
`python -m train.replay logs/*.jsonl`).

### Benchmark

```bash
# a candidate vs 5 opponents drawn from a pool, rotating through every seat
.venv/bin/python -m arena.tournament --hero apex --pool v1,v2,rangeev,nit,maniac,gen_eq --matches 1200
# every bot in random 6-bot tables
.venv/bin/python -m arena.tournament --royale v1,v2,rangeev,apex,nit,maniac --matches 2000
# the real server end-to-end
.venv/bin/python -m live.run_live_match --opponents nit,maniac,calling_station,mirror,v2 --matches 3
```

See [`docs/RUNNING.md`](docs/RUNNING.md) for training, prior fitting, CFR and language benchmarks.

## Credits

Builds on the team's earlier work (all vendored unchanged in `legacy/`, see `legacy/README.md`):
the team Monte Carlo bot (v1), Bot V2, and the RangeEV bot, whose tracker, Bayesian ranges and
EV method are the starting point of Apex. The official server is downloaded at setup and never
modified or redistributed (it has no license file).
