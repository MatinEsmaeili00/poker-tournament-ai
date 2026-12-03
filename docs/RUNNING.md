# Running everything

All commands from the repository root. `PY=.venv/bin/python`.

## 1. Setup (once)

```bash
python3 -m venv .venv
.venv/bin/pip install numpy "websockets>=13" "fastapi==0.115.0" "uvicorn[standard]==0.30.6" pytest maturin treys cma
.venv/bin/maturin develop --release -m core/Cargo.toml   # Rust core -> python module apex_core
$PY scripts/get_engine.py                                # official server @ 0382d60, sha256-verified
$PY -m pytest                                            # arena, core, Apex tests (~1 min)
```

`core/.cargo/config.toml` builds for the local CPU (`target-cpu=native`); rebuild on a different
machine. CUDA/C++ parts are optional (benchmarks and the GPU equity matrix):

```bash
cd native && g++ -O3 -march=native -fopenmp -o bench_cpp bench_cpp.cpp \
          && nvcc -O3 -arch=native -o bench_cuda bench_cuda.cu \
          && nvcc -O3 -arch=native -o hu_equity hu_equity.cu && cd ..
```

## 2. Play on the official server

```bash
$PY -m apex --player-id group-7 --name "Group 7" --url ws://SERVER_HOST:8000/ws -v
```

| option | default | meaning |
|---|---|---|
| `--budget` | 3.0 | hard seconds per turn before a safe action is sent (server limit 5) |
| `--models` | models/opponents.json | opponent models, loaded at start and saved after every hand |
| `--logs` | logs/ | JSONL of every message (input for learning, §5), plus `games-ID.jsonl` (one record per finished game) and `reviews/` (an automatic review of every game) |
| `--chip-ev` | off | disable the tournament utility |
| `--samples` | 2000 | Monte Carlo samples per decision |

Local rehearsal against the real server (starts uvicorn, our client, 5 opponents, plays and restarts):

```bash
$PY -m live.run_live_match --opponents nit,maniac,calling_station,mirror,v2 --matches 3
```

## 3. Benchmarks

```bash
# hero vs 5 opponents drawn from a pool; hero rotates through all seats
$PY -m arena.tournament --hero apex --pool v1,v2,rangeev,nit,maniac,calling_station --matches 2400 --seed 21 \
    --out results/my_run.json
# paired comparison of two runs made with the same --seed and pool
$PY -m bench.paired results/run_a.matches.json results/run_b.matches.json
# leak finder: hero vs 5 copies of every opponent type
$PY -m bench.vs_each --heroes apex,v2 --matches 200
# where a bot takes big risks / why it busts
$PY -m bench.analyze_hero --hero apex --pool nit --matches 100
# languages: Python vs Rust vs C++ vs CUDA
$PY bench/languages.py
# E17 why it loses: every hero decision judged against the opponents' REAL cards (arena only)
$PY -m bench.leaks --hero apex_final --field gavin --players 2 --matches 400 --out results/e17/leaks_hu_gavin
# E17 how much each opponent's bets say about his cards (implied noise per bot type)
$PY -m bench.bet_honesty --pool v1,v2,gavin,nit,maniac --players 6 --matches 300
# ... and dump every row, then fit the bluff read by maximum likelihood (leave-one-type-out CV)
$PY -m bench.bet_honesty --field v1 --players 2 --matches 80 --dump results/e17/honesty/hu_v1.jsonl
$PY -m train.fit_bluff_read --train "results/e17/honesty/train_*.jsonl" --heldout "results/e17/honesty/heldout_six.jsonl"
# our own bets judged by the real cards: deliberate bluffs vs "wrong bluffs" (value bets into better hands)
$PY -m bench.leaks --hero apex_final --field gavin,v2,v1,nit,maniac --matches 300 --out results/e17/bluff/wrong_live
# bluff more / less: continue_scale < 1 assumes opponents fold more when we bet (more bluffs)
$PY -m arena.tournament --hero 'apex_final:{"params":{"continue_scale":0.85}}' --field gavin,v2,v1,nit,maniac --matches 1200
```

The E17 experiments are scripts with their adoption rule written in the header before the run:
`results/e17/run_validate.sh`, `run_ablation.sh`, `run_validate_e17c.sh`, `run_bluff.sh`,
`run_wrong_bluffs.sh`. A config file can be seated with `'apex_final:{"config_path":"models/e17_config.json"}'`.

The CSC 4444 challenger can be seated as `gavin` (and `gavin_orig`) if a checkout of
GavinCouch/csc4444-poker-challenger is found at `$CHALLENGER_DIR`, `../csc4444-poker-challenger` or
`../repos/csc4444-poker-challenger` (its code is loaded from there, never copied; it needs a C compiler).

Bot names: legacy `v1 v2 rangeev calling_station fold_bot maniac mirror mirror_loose mirror_tight nit
random_bot stab_bot`; generated `gen_eq gen_chart gen_shove` (train) and `gen_lag gen_passive gen_eq1
gen_tilt` (held out); Apex variants in `arena/extra_bots.py`; any parameter vector as
`apex:{"p":{...},"tournament":true}`.

## 4. Training

```bash
# CMA-ES on tournament win rate, all cores, self-play copies in the population
$PY -m train.tune --generations 8 --popsize 12 --matches 300 --tournament --out results/tune/run1
# fit the tournament-utility volatility/drift from trajectories
$PY -m arena.tournament --royale v1,v2,apex,nit,maniac,gen_eq --matches 2000 --record-stacks --out results/util/r.json
$PY -m train.fit_utility results/util/r.matches.json --hero apex
# heads-up push/fold equilibrium (CFR+) on the GPU equity matrix
./native/hu_equity models/hu_equity.f32 20000 && $PY -m train.pushfold_cfr
```

Table-adaptive risk attitude (E14/E15, docs/LEARNING.md §2):

```bash
# oracle: the final bot with several fixed risk attitudes vs 5 copies of each opponent type
$PY -m bench.vs_each --heroes 'apex_final;apex_final:{"mu_me":50};apex_final:{"mu_me":80}' --matches 200 --out results/e14
$PY -m bench.oracle_mu results/e14
# table reads + chips/hand of the reference bot, then the regression (held-out families excluded)
$PY -m bench.vs_each --heroes apex_final --matches 200 --seed 1501 --out results/e15/features
$PY -m train.fit_mu results/e15/features/*.matches.json --exclude gen_lag,gen_passive,gen_eq1,gen_tilt \
    --out results/e15/drift_model.json
# CMA-ES on the table-read -> risk-attitude coefficients (half homogeneous, half mixed tables)
$PY -m train.tune_mu --generations 8 --popsize 8 --matches 300 --start "$(cat results/e15/tune_start.json)" \
    --out results/e15/tune
```

```bash
# E17: CMA-ES on the bluff read, heads-up risk floor and our own raise margin (half mixed six-seat
# tables, a quarter the class table, a quarter heads-up; held-out families never used)
$PY -m train.tune_noise --generations 10 --popsize 8 --matches 480 --out results/e17/tune
```

Any configuration file can be seated in the arena: `apex_final` (models/final_config.json),
`apex_v1` (E10 config), `apex_adaptive` (models/adaptive_config.json), or the final config with
overrides: `'apex_final:{"mu_me":80}'`, `'apex_final:{"priors_path":"models/priors_hf_bots.json"}'`.

## 5. Learning from recorded match data

Any JSONL where each line is a server state message works — the live client's `logs/*.jsonl`
(`{"type":"state","payload":{...}}`), arena recordings (`--record-dir`), or bare payloads.

```bash
# rebuild opponent models (persistent IDs -> one model per opponent) and use them in the next match
$PY -m train.replay logs/*.jsonl --out models/opponents.json
# population priors (empirical Bayes) for opponents never seen before
$PY -m train.fit_priors logs/*.jsonl --out models/priors.json
# what the bot has learned: every opponent's style numbers, bluff read and label, our results per table
$PY -m train.review models/opponents-YOUR-ID.json
# why a game was won or lost (written automatically after every live game to logs/reviews/)
$PY -m train.postmortem logs/YOUR-ID-*.jsonl --out logs/reviews
$PY -m train.postmortem logs/YOUR-ID-20261203-140000.jsonl --game 2      # one game
```

Every finished live game is recorded in `logs/games-YOUR-ID.jsonl` (one JSON line: players, final
chips, place, won/busted, and the bot's read of every opponent). Keep `logs/` private: it describes
other teams' bots (git-ignored).

Hugging Face data (both measured as harmful as priors, see docs/LEARNING.md §4):

```bash
# Pluribus / HandHQ hands (takara-ai/poker_hands, parquet shards in data/hf/poker_hands/)
$PY -m train.hf_priors data/hf/poker_hands/train-00000.parquet --source pluribus --out models/priors_hf_pluribus.json
# a 5-bot table with every hole card (optimatechlabs/signed-poker-hands-10m, bat_*.jsonl.gz in data/hf/optimatech/hands/)
$PY -m train.hf_bots data/hf/optimatech/hands --out models/priors_hf_bots.json
```

To record arena matches: `$PY -m arena.tournament ... --record-dir results/raw/rec`.
