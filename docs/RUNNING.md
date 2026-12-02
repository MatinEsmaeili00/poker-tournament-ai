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
| `--logs` | logs/ | JSONL of every message (input for learning, §5) |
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
```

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

## 5. Learning from recorded match data

Any JSONL where each line is a server state message works — the live client's `logs/*.jsonl`
(`{"type":"state","payload":{...}}`), arena recordings (`--record-dir`), or bare payloads.

```bash
# rebuild opponent models (persistent IDs -> one model per opponent) and use them in the next match
$PY -m train.replay logs/*.jsonl --out models/opponents.json
# population priors (empirical Bayes) for opponents never seen before
$PY -m train.fit_priors logs/*.jsonl --out models/priors.json
```

To record arena matches: `$PY -m arena.tournament ... --record-dir results/raw/rec`.
