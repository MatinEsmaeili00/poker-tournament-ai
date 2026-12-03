# PROGRESS

Living log of the tournament poker AI project: the to-do list, every experiment
(including failures), and the results. Newest log entries are at the bottom.

**Status:** complete and validated, including Phase 7. The tournament bot is `python -m apex` with
`models/final_config.json` (E10 parameters + the table-adaptive risk attitude of E15b). How it learns
(opponents, its own results, training, Hugging Face): `docs/LEARNING.md`.
Next steps when you have them: your recorded opponent logs → `train.replay` / `train.fit_priors`
(see docs/RUNNING.md §5), and re-running `tests/test_live.py` against the server version used on the day.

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
- [x] Literature notes: CFR / MCCFR, Bayesian opponent modeling, game-tree search, RL — what fits this setting → `docs/RESEARCH_NOTES.md`

### Phase 3 — fast core (prove each language choice with numbers)
- [x] Hand evaluator: Python vs Rust vs C++ vs CUDA (correctness vs official engine + speed) (E2)
- [x] Range-weighted Monte Carlo equity: Python vs Rust (multi-thread) vs CUDA (E2)
- [x] Python bindings for the chosen core (`apex_core`, PyO3 + maturin)

### Phase 4 — the new bot
- [x] Robust WebSocket client: never crash, never disconnect, decision deadline + safe fallback (`apex/client.py`)
- [x] Action tracker + Bayesian opponent model (from RangeEV/V2) on the fast core (E3)
- [x] Fix the nit leak: absolute preflop semantics + adaptive range cut (E7)
- [x] Re-raised situations with data-fitted priors (E8)
- [x] Tournament-aware utility with skill + opponent drift (E4/E4b/E8: +43 pp vs calling stations, ±0 on the pool)
- [x] Endgame-only utility (last 15/30 hands) vs always vs never (E12: +0.4 pp; always-on tuned utility wins)
- [ ] Simulation-based search (rollouts with opponent models) vs one-step EV — not built; see RESEARCH_NOTES §3
- [x] Client hardening: per-message error isolation (seat-loss bug found in review), 6 fault-injection tests
- [x] Large tables: core accepts up to 22 opponents (server allows 20 players)
- [x] Short-stack push/fold equilibrium via CFR+ on a GPU equity matrix (E6: **rejected**, −2.9 pp)

### Phase 5 — learning and training
- [x] Recorded match data loader (format documented) + opponent prior fitting (`train/replay.py`, `train/fit_priors.py`; E5)
- [x] Hugging Face data experiment (E9): human/Pluribus priors **hurt (−7.8 pp)**; not used
- [x] New opponent generator (parametric families) with a held-out test set (`arena/genbots.py`: 3 train, 4 test families)
- [x] Parallel self-play / tournament training of bot parameters (E10: CMA-ES, 26,400 matches)
- [x] More computation? 500 vs 2,000 vs 8,000 samples (E11: no difference)
- [x] Final configuration frozen as data: `models/final_config.json` (E10)
- [x] Final evaluation: unseen opponents, many seeds, paired confidence intervals (validation below)

### Phase 6 — release
- [x] Live harness on the real official server over WebSockets (`live/run_live_match.py`; first run: 0 rejected, 0 timeouts)
- [x] Final live test with the final bot (3 matches with restarts: 0 rejected, 0 timeouts, max 21 ms)
- [x] Docs: README (build + run), ALGORITHMS.md, RUNNING.md, TOURNAMENT_CHECKLIST.md, results

### Phase 7 — learn from every opponent type (request of 2026-12-02: "train it on different types of
opponents; even when it loses a game it learns from it, captures the other players' behavior and uses
the correct technique; can it learn from Hugging Face?")
- [x] E13: does Apex get better in later matches against the same opponents? → **no** (flat learning
  curve); corrects the earlier reading of the series field
- [x] E14: oracle — the best risk attitude per opponent type (19 types × 6 settings × 200 matches):
  best setting differs by table, +5.2 pp available on average, up to +23 pp
- [x] E15: table-adaptive play: read the table from the opponent models → choose the risk attitude
  (learned from many opponent types), plus learning from our own results across matches →
  round 1 +0.0 to +2.8 pp (n.s.), results memory ±0; **E15b (floor at the fixed value): +2.1 to
  +4.4 pp on new seeds, adopted**
- [x] E16: Hugging Face bot-population data (`optimatechlabs/signed-poker-hands-10m`) as priors → **−3.3 pp, not used**
- [x] Held-out validation of the adaptive bot vs the fixed-μ bot (paired, new seeds): E15b
- [x] Final validation vs V2/RangeEV/team v1 (seeds 9001, as before), live test, docs (`docs/LEARNING.md`)

### Phase 8 — why it still loses, and record every game (request of 2026-12-02: "the bot is still
losing, figure out why; every time it plays a game it needs to record that game and make it better";
"make our bot bluff and figure out the wrong bluff, does that help?")
- [x] Seat the CSC 4444 challenger in the arena (loaded from its checkout, code not copied: `arena/challenger.py`)
- [x] E17 diagnosis with the real cards (`bench/leaks.py`): every decision judged against the hands the
  opponents actually held → Apex reads frequent bettors' bets as strength (believed equity 0.33, real 0.51)
- [x] E17 measurement of each bot type's bet honesty: frequent bettors bet nearly random hands
- [x] Bluff read: noise of a bet = function of how often that player bets (`noise_map`), optional
  showdown correction (`learn_noise`); risk floor only while 2+ opponents remain (`mu_floor_hu`)
- [x] Record every game: game book `logs/games-ID.jsonl` + automatic review `logs/reviews/` (`train/postmortem.py`)
- [x] CMA-ES training of the bluff read, heads-up floor and our own bluffing (`train/tune_noise.py`)
- [x] Pre-registered validation on new seeds (class table, held-out families, heads-up) → **rejected**
  (class table +4.2 pp, but held-out families −5.0 pp)
- [x] Ablation: the bluff read is the whole class-table gain (+4.8 pp); heads-up floor dropped
- [x] Candidate E17c (bluff read + raise margin) validated on fresh seeds → **rejected** (heads-up v1/nit)
- [x] E17d: bluff read from bet frequency AND VPIP fitted on real-card data → VPIP adds nothing; no new candidate
- [x] Bluff experiment: bluffing more or less both lose; the current amount is about right (E17b)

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


### E3 — Apex v0 (RangeEV port on the Rust core) vs the existing bots

Hero vs 5 opponents drawn from the 12 existing bots, hero rotates seats; 2,400 matches, seed 21,
**same lineups/decks for every hero** (paired). Hero-only rows. `results/e3/`

| hero | win rate | chips | bust | bb/100 | ms mean/p99 |
|---|---|---|---|---|---|
| **V2** | **43.6% ± 2.0%** | 2438 | 55% | +137.7 | 16/43 |
| Apex v0 (2000 samples, η noise learning) | 28.4% ± 1.8% | 1663 | 71% | +104.6 | 1.2/5 |
| RangeEV | 27.6% ± 1.8% | 1613 | 72% | +88.1 | 3/9 |
| Apex port (400 samples, no η) | 26.3% ± 1.8% | 1539 | 73% | +84.2 | 0.6/3 |

The port reproduces RangeEV (paired diff −0.8 ± 2.0 pp). V2 is +15.2 ± 2.5 pp better than Apex v0.
`bench/analyze_hero.py`: most Apex busts come from preflop re-raise all-ins at ~49% equity.

### E4 / E4b — restricting all-ins; tournament utility (paired vs E3/E4, ± = 95% CI of the difference)

| variant | win rate | diff | chips | bb/100 |
|---|---|---|---|---|
| Apex v0 | 28.4% | — | 1663 | +104.6 |
| **apex_sized**: all-in only ≤ 25bb preflop / stack ≤ 1.5 pot postflop | **32.7%** | **+4.3 ± 1.8 vs v0** | 1910 | +130.0 |
| apex_tourn: utility, drift μ=0 | 24.3% | −4.1 ± 2.0 vs v0 | 1376 | +63.6 |
| apex_sized_tourn: sized + utility μ=0 | 28.5% | −4.1 ± 2.0 vs sized | 1611 | +92.0 |
| sized + utility μ=20, opponent drift 0.5 | 31.0% | −1.7 ± 2.1 vs sized | 1705 | +88.6 |
| sized + utility μ=40, opponent drift 0.5 | 34.4% | +1.8 ± 2.2 vs sized | 1808 | +81.1 |

- Restricting all-ins helps **both** win rate and chips: the shoves were not even good chip-EV bets
  (fold equity was overestimated).
- Utility fit: σ = 200 chips/√hand by maximum likelihood on 292k match states (log loss 0.316 vs 0.633
  for a constant); fitted drift: Apex +5, V2 +20–30 chips/hand.
- With zero drift, P(finish first among 6) is **convex** in one's own stack, so the utility *seeks*
  variance: a stack-doubling coin flip raises W from 0.167 to 0.192. That lost 4 pp. Adding our skill
  drift makes W concave (μ=40: 0.701 keep vs 0.682 flip) and the trend reverses (−4.1 → −1.7 → +1.8 pp),
  trading chips (+81 vs +130 bb/100) for win probability — the signature of a tournament utility.
  μ_me and σ are now training parameters.

### E5 — population priors from recorded matches (empirical Bayes)

1,500 recorded matches (Apex vs 12 existing bots + 3 TRAIN generated families), replayed through the
tracker: 7,500 opponent instances. Fitted: preflop continue at pot-odds 0.33 ≈ 0.43; **postflop continue
0.90 (RangeEV's hand-set prior: ~0.55)**; aggression pf_open 0.26 (Beta strength 2 = very diverse
population), post_open 0.13. Result on the pool: 32.2% vs 32.7% (−0.4 ± 2.0 pp) — **no effect**: the
per-opponent posteriors override the prior within a few dozen hands. Kept as infrastructure (it is the
path for the user's recorded tournament data), not as a gain.

### E6 — CFR+ heads-up push/fold equilibrium (GPU equity matrix)

- `native/hu_equity.cu`: 1326×1326 all-in equity matrix, 20k boards per pair = 1.76e10 trials in
  **2.66 s on the GB10 (6.6 G trials/s)**; agrees with the Rust core within MC error (AA vs KK 0.8275 vs 0.8259).
- `train/pushfold_cfr.py`: CFR+ (alternating updates, linear averaging), 2–25 bb; exploitability
  ≤ 0.0004 chips/hand at every depth (converged). 10 bb: SB shoves 58.4%, BB calls 37.4% (matches
  published HU Nash charts).
- Arena: heads-up matches at 10 bb vs the mixed pool, 3,000 paired matches: exploitative EV 63.2% vs
  Nash push/fold 60.3% (**−2.9 ± 1.5 pp**, +45 vs +29 bb/100). **Rejected**: against exploitable bots the
  opponent-model EV beats the equilibrium, as theory predicts. Module kept off (`pushfold=False`).

### E7 — the nit leak

Opponent-presence analysis of E3/E4: with a nit at the table V2 wins 43.9%, apex_sized 23.9%.
Diagnostic, hero vs 5 nits (300 matches, seed 71):

| variant | win rate | bust | bb/100 |
|---|---|---|---|
| V2 | 40.3% | 49% | +45.1 |
| apex_sized | 7.0% | 93% | −110.2 |
| + absolute preflop semantics | 15.7% | 74% | −14.2 |
| + no η mixing | 30.7% | 48% | +23.1 |
| + adaptive cut width | 26.0% | 62% | +15.2 |
| **+ all three (`apex_fix`)** | **41.0%** | 36% | +40.2 |

Root causes (all inherited from RangeEV's model, plus one of mine):
1. Preflop frequencies ("the nit continues 5% of the time facing a raise") are measured mostly from
   first actions, i.e. over the *full* range, but RangeEV applies them to the *already narrowed* range:
   after the nit raises (top ~6%), the model believed it folds 95% of those premiums to a 3-bet.
   Fix: preflop thresholds on absolute strength (V2 does the equivalent with `pf_cont / width`).
2. The soft range cut has a fixed width of 0.06 percentile: a 6%-wide range is blurred to ~15%.
   Fix: width ≤ kept fraction / 3.
3. My η noise mixing (prior mean ≈ 0.2 uniform hands in every range) inflates equity against tight
   players until showdowns teach otherwise. Removed.

### E8 — re-raised situations (data-fitted) and the drift utility on the full pool

Leak finder (`bench/vs_each.py`, hero vs 5 copies of each of 19 opponent types, 200 matches each,
apex_fix vs V2): equal on most types, two leaks — **5 calling stations: 47.0% vs 79.5%** (Apex makes
+1286 bb/100 but busts 53%) and **5 V2: 7.5% vs 25.0%**.

Cause of the V2 leak, same family as E7: RangeEV's continue rate is used for players who have
*already bet this street*, so raising a bettor looked like it had fold equity. New situations
`pf_reraised`/`post_reraised` with their own continue and aggression models. Their priors were
first guessed (0.60/0.65 → nits regressed 40.5% → 31.5%) and then **fitted on 1,000 recorded matches**:
bettors continue **0.94 preflop / 0.99 postflop** when raised, re-raise again 0.57 / 0.78.
With fitted priors: vs 5 nits **60.0%** (+64 bb/100, V2 40.5%); vs 5 V2 12.0% (V2-in-that-seat 25% ± 6;
a 6-V2 table is near a mirror match, par 16.7% — the remaining gap is small, see chip-flow below).

`bench/chipflow.py` (net chips by the hero's last decision): Apex's biggest costs vs V2 are folds
to flop/turn bets (−45.5k / −26.4k over 80 matches) — but V2 in the same seat shows the same
costs (−43.4k / −20.7k). Not a leak.

Drift utility vs 5 calling stations (200 matches): chip EV 47.0% (bust 53%, +1286 bb/100) →
μ=40: 73.5% (bust 26%) → **μ=80: 90.0% (bust 10%, +366 bb/100)**: gives up 70% of the chips to
almost never bust. On the full pool (2,400 paired matches, seed 21):

| hero | win rate | paired diff vs apex | chips | bb/100 |
|---|---|---|---|---|
| apex_fix (E7) | 42.6% | −1.5 ± 1.5 | 2380 | +148.6 |
| **apex** (+ re-raised situations) | **44.1% ± 2.0%** | — | 2468 | +156.0 |
| apex + utility μ=40, opp-drift 0.5 | 43.5% | −0.6 ± 2.3 | 2182 | +104.2 |
| apex + utility μ=80, opp-drift 1.0 | 42.5% | −1.7 ± 2.4 | 2036 | +81.8 |
| V2 (E3) | 43.6% | −0.5 ± 2.5 | 2438 | +137.7 |

Uniform risk aversion is great against bleeding opponents and costly elsewhere; the risk attitude
must adapt per table (opponent-drift weight vs own drift) → tuned in E10.

### E9 — Hugging Face hand histories as priors

`train/hf_priors.py` replays PHH hands from `takara-ai/poker_hands` (CC-BY-4.0; shard 0 holds all
10,000 Pluribus hands and 440k HandHQ hands) into exactly the statistics Apex learns:

| statistic | student-bot pool (E8 recordings) | Pluribus + pros (10k hands) | HandHQ humans (124k 6-max hands) |
|---|---|---|---|
| continue vs postflop bet @ pot odds 0.33 | **0.89** | 0.41 | 0.37 |
| continue when raised after betting (post) | **0.99** | 0.43 | 0.55 |
| re-raise when re-raised postflop | **0.78** | 0.06 | 0.13 |
| continue vs preflop raise @ 0.33 | 0.37 | 0.24 | 0.25 |
| c-bet frequency (post_open) | 0.13 | 0.33 | 0.37 |

Bots are calling stations compared to humans. Arena (2,400 paired matches): Apex with Pluribus
priors **36.3% vs 44.1% (−7.8 ± 2.3 pp)**; with priors fitted on the bot population 44.0% (−0.1 ± 2.0).
**Conclusion: Hugging Face data can be used (license OK, pipeline works), but it describes a
different population and makes the bot bluff into callers. It is not used. Recorded data from the
actual tournament field is what the pipeline is for.**

### E10 — CMA-ES tournament training (parallel, self-play)

`train/tune.py`: 10 parameters (realization pre/flop/turn, position bonus, raise margin, preflop
all-in depth, postflop all-in stack/pot, utility σ, μ_me, opponent-drift weight), tournament utility
on, popsize 10 + the CMA mean as incumbent, 400 matches per candidate per generation (4,400 matches/
generation on 20 cores, ~8 min), training population = 12 existing bots + 3 TRAIN families (×2) +
30% of lineups with a copy of Apex (self-play), new seeds every generation, common random numbers
inside a generation. 6 generations, 26,400 matches, 49 minutes.

| gen | best | mean | incumbent | r_pre | r_flop | r_turn | margin | pre all-in bb | post all-in ×pot | μ_me | opp-drift |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | .385 | .332 | .378 | .90 | .93 | .96 | .020 | 25.0 | 1.50 | 20 | 1.00 |
| 1 | .380 | .324 | .355 | 1.00 | .88 | .98 | .020 | 24.0 | 1.70 | 31 | 0.79 |
| 2 | .410 | .356 | .360 | .95 | .88 | .96 | .038 | 20.7 | 1.14 | 45 | 0.72 |
| 3 | .410 | .356 | .388 | .92 | .88 | .95 | .045 | 16.5 | 0.50 | 36 | 0.50 |
| 4 | .436 | .423 | .445 | .82 | .83 | .93 | — | — | — | — | — |
| 5 | .485 | .442 | .472 | .79 | .83 | .89 | .052 | 19.0 | 0.50 | 32 | 0.20 |
| final mean | | | | **.77** | **.78** | **.84** | **.049** | 26.9 | **0.50** | 27 | 0.08 |

(Scores are not comparable across generations — new seeds each time.) The direction is consistent:
value equity more conservatively (the tuner rediscovered V2-like realization factors 0.77–0.84),
raise only with a clear edge, do not stack off postflop unless the stack is ≤ half the pot,
moderate risk aversion.

**Paired verdict on the standard pool** (2,400 matches, seed 21 — seeds never used in training; the
legacy bots were in the training population, so the held-out validation below is the real test):

| hero | win rate | paired diff | bust | bb/100 | ms mean/p99 |
|---|---|---|---|---|---|
| Apex untuned (E8) | 44.1% | — | 54% | +156.0 | 1.1/4 |
| tuned parameters, chip EV | 47.0% | +2.9 ± 2.2 vs untuned | 48% | +141.5 | 1.1/4 |
| **tuned parameters + tournament utility** | **49.6% ± 2.0%** | **+5.5 ± 2.4 vs untuned; +2.6 ± 2.2 vs tuned chip EV** | 49% | +109.9 | 11/25 |
| V2 (E3) | 43.6% | tuned+utility is **+6.0 ± 2.6** better | 55% | +137.7 | 16/43 |

The utility again **trades chips for wins** (−191 chips vs the chip-EV version, +2.6 pp win rate).
This configuration is frozen in `models/final_config.json` (bot `apex_final`, also what `python -m apex` plays).

### E12 — utility only in the last 15 / 30 hands

| variant | win rate | paired diff vs chip EV |
|---|---|---|
| utility (μ=20, drift 1.0) in the last 15 hands | 44.5% | +0.4 ± 0.4 |
| … last 30 hands | 44.2% | +0.1 ± 0.5 |

A small but very precisely measured gain (the first 70–85 hands are identical, so the paired CI is
tight). The benefit of the utility is mostly *not* in the endgame: it comes from avoiding busts all
match long, which the always-on tuned utility captures (E10).

### E11 — does more computation help? (2,400 paired matches each)

| samples / decision | win rate | paired diff vs 2,000 | bb/100 | ms mean/p99/max |
|---|---|---|---|---|
| 500 | 44.7% | +0.5 ± 1.9 | +157.5 | 0.5/2/13 |
| 2,000 (default) | 44.1% | — | +156.0 | 1.1/4/19 |
| 8,000 | 44.4% | +0.3 ± 1.7 | +157.4 | 7.1/71/145 |

**No.** The decision quality is limited by the opponent model, not by Monte Carlo noise. This is
why the GPU (0.14 ms per 100k samples, E2) is not used in the live bot: it would add a CUDA
dependency for zero measured gain. The GPU is used where bulk compute matters (E6 equity matrix).

### Final validation (held-out; `bench/validate.py`, `results/validation/`)

New seed range (9001+) never used before; every hero plays the identical 1,200 matches per field.
Fields: **heldout** = only the 4 TEST generated families (never used in development or tuning);
**legacy** = the 12 existing bots; **mixed** = all 19 opponent types; **series** = mixed, 5 consecutive
matches with the same opponents (instructor restarts; tests opponent memory across matches).

| field | hero | win rate | mean chips | bust | bb/100 | latency ms mean/p99/max | illegal | timeouts | errors |
|---|---|---|---|---|---|---|---|---|---|
| heldout | apex_final | 46.2% ± 2.8 | 2489 | 54% | +156.8 | 11.0/26/74 | 0 | 0 | 0 |
| heldout | v2 | 39.8% ± 2.8 | 2391 | 59% | +224.7 | 17.0/42/121 | 0 | 0 | 0 |
| heldout | rangeev | 25.8% ± 2.5 | 1547 | 74% | +176.3 | 2.9/10/24 | 0 | 0 | 0 |
| heldout | v1 | 18.3% ± 2.2 | 1095 | 81% | +25.7 | 11.5/27/94 | 14 | 0 | 0 |
| legacy | apex_final | 48.1% ± 2.8 | 2304 | 51% | +102.9 | 11.5/24/71 | 0 | 0 | 0 |
| legacy | v2 | 44.4% ± 2.8 | 2484 | 54% | +153.6 | 15.4/41/126 | 0 | 0 | 0 |
| legacy | rangeev | 25.8% ± 2.5 | 1512 | 73% | +79.1 | 3.0/9/39 | 0 | 0 | 0 |
| legacy | v1 | 20.3% ± 2.3 | 1115 | 78% | +18.1 | 11.6/27/81 | 10 | 0 | 0 |
| mixed | apex_final | 46.8% ± 2.8 | 2287 | 51% | +101.1 | 11.5/25/76 | 0 | 0 | 0 |
| mixed | v2 | 40.5% ± 2.8 | 2273 | 57% | +135.9 | 15.4/41/88 | 0 | 0 | 0 |
| mixed | rangeev | 25.8% ± 2.5 | 1504 | 74% | +84.5 | 2.9/8/32 | 0 | 0 | 0 |
| mixed | v1 | 18.2% ± 2.2 | 1017 | 81% | +2.9 | 11.6/26/93 | 14 | 0 | 0 |
| series | apex_final | 51.2% ± 2.8 | 2447 | 47% | +109.4 | 11.3/24/63 | 0 | 0 | 0 |
| series | v2 | 40.4% ± 2.8 | 2272 | 56% | +128.8 | 15.4/41/103 | 0 | 0 | 0 |
| series | rangeev | 24.2% ± 2.4 | 1411 | 74% | +69.7 | 2.9/9/26 | 0 | 0 | 0 |
| series | v1 | 16.8% ± 2.1 | 926 | 82% | -12.5 | 11.6/28/81 | 3 | 0 | 0 |

Paired differences (same matches):

| field | apex_final vs | win rate | paired diff (pp) | bust diff (pp) | chips diff |
|---|---|---|---|---|---|
| heldout | rangeev | 46.2% vs 25.8% | **+20.5 ± 3.5** | -20.4 ± 3.5 | +942 ± 196 |
| heldout | v1 | 46.2% vs 18.3% | **+27.9 ± 3.3** | -26.9 ± 3.3 | +1394 ± 185 |
| heldout | v2 | 46.2% vs 39.8% | **+6.4 ± 3.4** | -5.2 ± 3.4 | +98 ± 194 |
| legacy | rangeev | 48.1% vs 25.8% | **+22.2 ± 3.5** | -22.8 ± 3.5 | +792 ± 188 |
| legacy | v1 | 48.1% vs 20.3% | **+27.8 ± 3.4** | -27.3 ± 3.4 | +1189 ± 175 |
| legacy | v2 | 48.1% vs 44.4% | **+3.7 ± 3.6** | -3.1 ± 3.6 | -180 ± 191 |
| mixed | rangeev | 46.8% vs 25.8% | **+21.1 ± 3.5** | -22.6 ± 3.6 | +783 ± 189 |
| mixed | v1 | 46.8% vs 18.2% | **+28.6 ± 3.4** | -29.8 ± 3.4 | +1270 ± 176 |
| mixed | v2 | 46.8% vs 40.5% | **+6.4 ± 3.7** | -5.6 ± 3.7 | +13 ± 192 |
| series | rangeev | 51.2% vs 24.2% | **+26.9 ± 3.6** | -27.4 ± 3.6 | +1036 ± 186 |
| series | v1 | 51.2% vs 16.8% | **+34.4 ± 3.4** | -35.2 ± 3.4 | +1521 ± 175 |
| series | v2 | 51.2% vs 40.4% | **+10.8 ± 3.7** | -8.8 ± 3.7 | +175 ± 188 |

**Apex beats every existing bot in every field**: +3.7 to +10.8 pp over V2 (the strongest), +20 to
+27 pp over RangeEV, +28 to +34 pp over the team's v1. Its advantage is largest in the series field
(+10.8 pp); E13 shows this comes from that field's lineups, not from opponent memory. Apex never made an illegal
action, timed out or errored; v1 made 3–14 illegal raises per field (the short-all-in rule).

### Final live test on the real official server (`live/run_live_match.py`)

Unmodified server (`0382d60`, default config: 6 players, 1000 chips, 10/20, 100 hands, 5 s), real
WebSockets, the exact tournament bot (`python -m apex`, `models/final_config.json`) against nit,
maniac, calling_station, V2, gen_eq; instructor observer presses Start and Restart:

| matches | Apex wins | decisions | latency mean / p99 / max | rejected actions | server timeouts |
|---|---|---|---|---|---|
| 3 (35, 100, 100 hands) | 2 | 179 | 11.2 / 20.6 / 20.8 ms | 0 | 0 |

The live JSONL log replayed through `train.replay` gives the same five opponent models the client
saved itself (maniac raises 87% unopened, nit continues 20% vs raises, calling station 81%).

### E13 — does Apex learn across matches? (learning curve in the series field)

The series field plays 5 consecutive matches with the same bot objects (240 lineups × 5). Win rate by
match index, same matches for every hero (`results/validation/series__*.matches.json`):

| hero | match 1 | match 2 | match 3 | match 4 | match 5 |
|---|---|---|---|---|---|
| apex_final | 51.2% | 53.8% | 51.0% | 50.4% | 49.4% |
| v2 | 37.1% | 35.0% | 49.2% | 39.6% | 41.2% |

(± 6.3 pp each.) **Flat.** Apex already wins 51% of *first* matches, so carrying opponent models into
later matches adds nothing measurable; the series field's +10.8 pp over V2 is a property of its 240
lineups (V2 is weak on them), not of memory. Reason: the opponent model's statistics converge within
a few dozen hands (same finding as E5), so after one match there is little left to learn *about the
opponents*. What the bot never learns is *how to play this table* (its risk attitude is fixed) — E14/E15.

### E14 — oracle: the best risk attitude depends on the table

The final bot with its utility drift μ (its assumed edge, chips/hand; E4) fixed at 6 values, against
5 copies of each of the 19 opponent types (200 matches per cell, same seeds for every μ, seed 1401;
`bench/oracle_mu.py`, `results/e14/`). Win rate %:

| opponents (x5) | mu 10 | mu 26.53 | mu 50 | mu 80 | mu 130 | mu 200 | best mu | gain vs final | chips/hand at mu 26.5 |
|---|---|---|---|---|---|---|---|---|---|
| calling_station | 56.5 | 72.0 | 89.5 | 94.5 | 95.0 | 79.0 | 130 | +23.0 | +96 |
| fold_bot | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 10 | +0.0 | +21 |
| gen_chart | 32.5 | 38.5 | 28.0 | 26.0 | 24.0 | 13.5 | 26.53 | +0.0 | +5 |
| gen_eq | 49.0 | 53.0 | 57.0 | 63.0 | 54.5 | 46.2 | 80 | +10.0 | +46 |
| gen_eq1 | 37.5 | 52.0 | 64.5 | 66.5 | 59.8 | 52.0 | 80 | +14.5 | +55 |
| gen_lag | 29.5 | 31.0 | 24.5 | 15.5 | 10.0 | 3.0 | 26.53 | +0.0 | +9 |
| gen_passive | 61.0 | 75.0 | 80.0 | 90.0 | 87.5 | 69.0 | 80 | +15.0 | +52 |
| gen_shove | 31.5 | 38.5 | 41.0 | 35.2 | 34.0 | 19.5 | 50 | +2.5 | +4 |
| gen_tilt | 48.0 | 56.5 | 57.5 | 51.5 | 46.0 | 41.5 | 50 | +1.0 | +42 |
| maniac | 21.0 | 27.5 | 28.0 | 20.0 | 0.5 | 0.0 | 50 | +0.5 | +10 |
| mirror | 54.5 | 63.5 | 65.0 | 68.5 | 67.5 | 58.5 | 80 | +5.0 | +48 |
| mirror_loose | 52.0 | 53.0 | 63.5 | 60.5 | 55.0 | 52.0 | 50 | +10.5 | +56 |
| mirror_tight | 59.0 | 70.0 | 73.0 | 68.0 | 69.5 | 51.0 | 50 | +3.0 | +40 |
| nit | 63.0 | 60.0 | 63.0 | 65.5 | 65.5 | 31.0 | 80 | +5.5 | +9 |
| random_bot | 41.5 | 44.0 | 47.0 | 39.5 | 18.0 | 7.5 | 50 | +3.0 | +26 |
| rangeev | 19.5 | 19.5 | 12.5 | 8.5 | 4.0 | 3.0 | 26.53 | +0.0 | +3 |
| stab_bot | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 | 80 | +0.0 | +21 |
| v1 | 55.5 | 65.0 | 68.5 | 63.0 | 70.5 | 63.0 | 130 | +5.5 | +51 |
| v2 | 12.0 | 13.5 | 8.2 | 4.0 | 1.5 | 3.0 | 26.53 | +0.0 | -7 |

mean oracle gain over the fixed mu: +5.2 pp

- **The right risk attitude depends on who is at the table.** Against soft tables (calling stations,
  passive bots, equity-vs-one-hand bots) a cautious utility (μ 80–130) wins up to **+23 pp** more: the
  bot is far better than them, so it should never risk its stack on a coin flip. Against tough or
  hyper-aggressive tables (V2, RangeEV, chart bots, LAGs, maniacs) caution is a disaster (V2: 13.5% → 1.5%
  at μ = 130; maniacs: 27.5% → 0.5%) because they take the blinds and pots it gives up.
- **The best μ tracks the bot's real edge** at that table (last column: realized chips/hand at μ 26.5):
  soft tables 40–96 chips/hand → best μ 50–130; tough tables ≤ 10 → best μ 26.5. That is what the
  utility theory says μ should be (E4).
- A single fixed μ cannot do both: μ = 50 is +2.1 pp on average but loses 5–10 pp on the tough tables.
  Choosing per table would gain **+5.2 pp on average** (oracle). → E15: learn to choose μ from the
  table read.

### E16 — Hugging Face again, with BOT data instead of human data

`optimatechlabs/signed-poker-hands-10m` (CC-BY-4.0, "OptimaTech Labs and Appently, Signed Poker Hands
10M (2026)") is the closest thing on Hugging Face to a bot field: five bots at one table, every hole
card and action. `train/hf_bots.py` converts its hands (format verified: chips balance in 100% of
hands) into the same replay as E9; 200,000 hands → `models/priors_hf_bots.json`.

| statistic | student-bot pool (E8) | **HF bot table** | Pluribus (E9) | HandHQ humans (E9) |
|---|---|---|---|---|
| continue vs postflop bet @ pot odds 0.33 | **0.89** | 0.47 | 0.41 | 0.37 |
| continue when raised after betting (post) | **0.99** | 0.42 | 0.43 | 0.55 |
| re-raise when re-raised postflop | **0.78** | 0.00 | 0.06 | 0.13 |
| continue vs preflop raise @ 0.33 | 0.37 | 0.32 | 0.24 | 0.25 |
| c-bet frequency | 0.13 | 0.47 | 0.33 | 0.37 |

These bots were built to imitate human "characters", and they fold like humans. Arena, final bot,
standard pool, 2,400 paired matches (seed 21): default priors **49.5%**, HF bot priors **46.1%
(−3.3 ± 2.1 pp)**, more busts (+4.0 pp). Less harmful than human priors (−7.8 pp) but still harmful.
**Answer to "can it learn from Hugging Face?": it can read the data (two converters, licenses OK),
but no dataset on Hugging Face describes bots like the ones in this tournament, and every prior
built from one made the bot worse. What it learns from instead is the opponents themselves —
during the match (E3–E8), from recorded logs of real opponents (E5), and from training against
many opponent types (E10, E15).**

### E15 — learning the risk attitude from the table read (trained on many opponent types)

**Table read** (`apex/adaptive.py`): the average of the opponents' learned style numbers — VPIP, PFR,
P(continue vs a postflop bet), P(continue vs a preflop raise), bet frequency when checked to, raise
frequency unopened. **Data**: the final bot vs 5 copies of each TRAIN type and a mixed TRAIN pool,
5,400 matches (seed 1501/1502), end-of-match table read + chips/hand. A linear model
(`train/fit_mu.py`, held-out families excluded) reproduces the chips/hand of every type (calling
station: 99 realized vs 84 predicted; V2 −7 vs −2; nit 10 vs 14; mixed pool 18 vs 20). Starting
point: μ = 20 + 1.2 × predicted chips/hand (the E14 relation between best μ and edge).

**Training** (`train/tune_mu.py`): CMA-ES over intercept + 4 coefficients (VPIP, PFR, bet when checked
to, raise unopened), 8 generations × (8 candidates + incumbent + fixed-μ reference) × 300 matches =
24,000 matches, half homogeneous / half mixed tables of the 15 TRAIN types, new seeds each
generation. Incumbent minus fixed μ per generation: +1.2, +9.0, +2.7, +2.7, +3.0, −0.3, +2.0, −0.3 pp.
Result: μ = 0.6 + 189·VPIP − 400·PFR + 108·bet-when-checked-to − 270·raise-unopened, clipped to [10, 150]:
loose-passive tables → cautious (μ up to 150), raise-happy tables → μ 10.

**Validation round 1** (rule fixed in advance; new seeds 9501/9502; `results/e15/validation_round1.txt`):

| field | adaptive | v1 (fixed μ) | paired diff |
|---|---|---|---|
| held-out families | 51.6% | 49.1% | +2.5 ± 2.8 |
| existing bots | 50.2% | 50.2% | −0.1 ± 3.0 |
| mixed | 46.6% | 46.6% | +0.0 ± 3.0 |
| 5-match series | 49.6% | 46.8% | +2.8 ± 3.5 |
| 5 copies of each of 19 types (mean) | 56.3% | 55.5% | big gains: calling station 78.0 → **94.5**, gen_passive 72.0 → **86.0**, mirror_tight 66.0 → 75.5; losses: random_bot 48.0 → 39.0, rangeev 22.0 → 15.5, gen_shove 43.5 → 38.5 |
| results memory on top (series) | 49.6% | — | +0.2 ± 2.2 vs adaptive alone: **no effect**, stays off |

Not significant overall. Diagnosis from the μ the bot actually used (`mu_end`): it drops to the floor
μ = 10 at every raise-happy table (random, RangeEV, maniac, shove, V2), but in E14 μ < 26.5 was
never the best on any TRAIN type. **E15b**: the same map with the floor raised to 26.5 (the v1 value),
so it can only become *more* cautious than v1, at tables it reads as soft. Validated on new seeds
(9601/9602), since round 1's seeds have now been looked at.

### E15b — the same map with a floor at the fixed value (new seeds 9601/9602; adopted)

`models/adaptive_config2.json` = round 1's map with μ ≥ 26.53. It plays exactly like v1 at tables it
reads as tough, and more cautiously at tables it reads as soft. `results/e15/validation_round2.txt`:

| field | adaptive (floor) | v1 (fixed μ) | paired diff | bust diff |
|---|---|---|---|---|
| held-out families | **54.2%** | 49.8% | **+4.4 ± 2.4** | −4.7 ± 2.4 |
| existing bots | **49.7%** | 46.5% | **+3.2 ± 1.7** | −3.0 ± 1.7 |
| mixed (19 types) | **49.5%** | 47.4% | **+2.1 ± 1.7** | −2.1 ± 1.6 |
| 5-match series | 49.5% | 48.7% | +0.8 ± 2.4 | −1.2 ± 2.4 |

5 copies of each type (200 matches each): mean 56.6% vs 54.7%. Calling station 80.0 → **96.5**,
gen_passive (held out) 69.0 → **81.5**, v1 57.5 → **66.0**, mirror_tight 66.5 → 73.5; unchanged at
every tough table (V2, RangeEV, maniac, LAG, chart, shove: identical play); small, non-significant
losses at mirror_loose (−4), random_bot (−4), gen_tilt (−2.5). Same pattern as E10's utility: fewer
chips (bb/100 down) and fewer busts, more wins. Latency unchanged (11 ms mean).
**Adopted**: `models/final_config.json` (the E10 configuration is kept as `models/final_config_v1.json`,
arena name `apex_v1`).

### Final validation of the adaptive bot (seeds 9001, the same 1,200 matches per field as before)

`results/validation/summary.md`, `results/validation/paired_adaptive.md`. Apex = adaptive (now
`models/final_config.json`), Apex E10 = the previous final configuration:

| field | Apex | Apex E10 | V2 | RangeEV | team v1 | Apex − Apex E10 | Apex − V2 |
|---|---|---|---|---|---|---|---|
| held-out families | **52.1%** | 46.2% | 39.8% | 25.8% | 18.3% | **+5.8 ± 2.4** | **+12.2 ± 3.4** |
| existing bots | **49.9%** | 48.1% | 44.4% | 25.8% | 20.3% | **+1.8 ± 1.6** | **+5.5 ± 3.6** |
| mixed (19 types) | **47.9%** | 46.8% | 40.5% | 25.8% | 18.2% | +1.1 ± 1.7 | **+7.5 ± 3.6** |
| 5-match series | **51.8%** | 51.2% | 40.4% | 24.2% | 16.8% | +0.6 ± 2.4 | **+11.4 ± 3.6** |

Standard pool (seed 21, 2,400 matches): **50.9%** (+1.4 ± 1.1 vs E10, +7.3 ± 2.6 vs V2). Across both
validation seed sets (9601 and 9001; 9,600 paired matches) the adaptive bot is ahead of the E10
configuration in all 8 field runs (+0.6 to +5.8 pp), largest on the held-out families. 0 illegal
actions, 0 timeouts, 0 errors; 11 ms mean.

Live, real official server (`live/run_live_match.py`, final config, vs nit, maniac, calling station,
V2, gen_eq; instructor Start + Restart): 3 matches, **2 wins**, 344 decisions, latency 12.7 / 20.4 /
20.7 ms (mean / p99 / max), 0 rejected actions, 0 server timeouts. `train.review` on the saved models
labels the opponents correctly (nit, maniac, calling station, loose equity bot). The results memory
file was written and reloaded. All 54 tests pass (incl. the real-server test).

### E17 — why Apex still loses: it reads bluffs as value (diagnosis with the real cards)

Benchmarks by the user (`apex-vs-challenger`, `poker-bots-compared`) showed Apex losing to the CSC 4444
challenger (heads-up 28% vs 72%; six seats 23.5% vs 34.6%) and to V2 heads-up (18%). `bench/leaks.py`
replays matches and judges every Apex decision against the opponents' REAL cards (visible in the
arena only; the bot never sees them). 400 matches per row, `results/e17/leaks_*.md`:

| table | Apex win | chips/100 hands at showdown / without | facing a postflop bet: fold | believed equity | **real equity** |
|---|---:|---:|---:|---:|---:|
| heads-up vs challenger | 24.0% | +207 / −530 | 63% | 0.33 | **0.51** |
| heads-up vs V2 | 18.8% | +442 / −2064 | 68% | 0.34 | **0.52** |
| heads-up vs v1 | 83.8% | +4100 / −1520 | 78% | 0.30 | 0.27 |
| heads-up vs nit | 99.5% | −60 / +1190 | 70% | 0.34 | 0.25 |
| class table (challenger, V2, v1, nit, maniac) | 22.2% | +832 / −449 | 69% | 0.30 | **0.45** |
| training pool (15 types) | 55.0% | +2250 / −65 | 74% | 0.30 | 0.36 |

When V2 or the challenger bets, Apex thinks it has a third of the pot when it really has half, and folds
hands that were ahead. Against value bettors (v1, nit) its read is right (slightly optimistic). On the
river against the challenger it folded hands with 76% real equity to small bets.

**Why** (`bench/bet_honesty.py`: for each opponent action, where his real hand sat in the range Apex held):
the tracker assumes a bet comes from the top f of the bettor's range plus 10% noise (`RAISE_NOISE`). For
each bot type, the share of bets from below that cut, converted to the noise it implies:

| bettor (six seats, 300 matches) | bets when first to act, f | implied noise | mean percentile of his real hand |
|---|---:|---:|---:|
| stab_bot, random_bot, rangeev | 0.29–0.43 | 0.91–1.24 | 0.32–0.45 |
| **V2** | 0.30 | **0.89** | 0.48 |
| **challenger** | 0.27 | **0.82** | 0.54 |
| gen_lag | 0.34 | 0.81 | 0.55 |
| gen_eq, gen_eq1, gen_chart, gen_tilt | 0.20–0.26 | 0.46–0.59 | 0.71–0.75 |
| v1, mirror family | 0.11–0.18 | 0.37–0.51 | 0.80–0.89 |
| nit (preflop raises) | 0.09 | 0.07 | 0.97 |

Frequent bettors (fold-equity bots: they bet whenever folds pay, whatever their cards) bet nearly random
hands; rare bettors bet strong ones. Preflop raises show the same pattern (V2 raises 52% of first-in spots
with noise 0.90; nit 9% with 0.07). A fixed noise cannot fit both: heads-up, a strong fixed noise
(0.9 postflop) lifts Apex from 25.5% to 46.0% vs the challenger and from 22.2% to 43.2% vs V2, but drops
it from 82.5% to 61.3% vs v1 (400 matches each).

**Fix: the bluff read.** The noise of each opponent's raise is a function of how often HE makes that
raise, learned every hand: `noise = clip(a + b·f, 0.02, 0.95)` preflop and postflop (`noise_map`);
caps on checks and calls shrink by the same factor (if his raises are random, a check does not deny a
strong hand). Hand-set start (a, b) = (−0.1, 3.3) postflop, (0, 1.6) preflop:

| (400 matches each, same seeds) | live bot | + bluff read |
|---|---:|---:|
| heads-up vs challenger | 25.5% | **43.8%** |
| heads-up vs V2 | 22.2% | **44.5%** |
| heads-up vs v1 | 82.5% | 77.8% |
| heads-up vs nit | 99.0% | 95.5% |
| class table, six seats (600) | 22.8% | **28.2%** |
| training pool + challenger, six seats (600) | 46.2% | 46.3% |

**Second leak: the maniac heads-up.** Apex folds 94% to its all-ins (real equity 0.50 at price 0.49).
The tournament utility with μ = 26.5 (E15b floor) waits for better spots that never come: 31.2% →
55.8% with the floor removed, 59.8% with chip EV. At six seats a low μ never helped (E14), so the floor
now applies only while two or more opponents remain (`mu_floor_hu`). E15b's lesson ("bounds from the
oracle data") was incomplete: the oracle data had no heads-up tables.

**Learning from shown bluffs** (`learn_noise`): every showdown checks the hands a player bet with
against the range held at that moment, L(noise) = noise·f + (1 − noise)·[hand in the top f], per action
class. Alone it learns too slowly and with a bias: a heads-up game against the challenger often lasts
~20 hands (4 showdowns), and his bluffs rarely reach a showdown (they win when Apex folds, and give up
when Apex bets), so the shown bets look stronger than his bets are. Heads-up vs the challenger: 25.5% →
28.2%. It is kept as a correction on top of the frequency read (prior worth 8 showdowns), and tested in
the validation as `apex_e17_sd`.

**Recording every game.** The live client already wrote every message to `logs/ID-time.jsonl`. Now
each finished game also gets a record in `logs/games-ID.jsonl` (players, final chips, place, won or lost,
and the bot's read of every opponent: style, bet frequency, bluff read) and an automatic review in
`logs/reviews/` (`train/postmortem.py`, run in a separate low-priority process): where the chips went,
how often we folded to each opponent's bets, the bluffs each opponent showed, the biggest losing hands.
The opponent models, including the showdown evidence of the bluff read, are saved after every hand and
reloaded after a restart, so every game, won or lost, feeds the next one.

**Tuning (CMA-ES, `train/tune_noise.py`, `results/e17/tune/`).** 7 numbers (the two bluff-read lines,
the call noise, the heads-up floor, our raise margin), 10 generations × 8 candidates, 480 matches per
candidate per generation (half six-seat pools of the 15 training types + the challenger, a quarter the
class table, a quarter heads-up), score = win share. The generation scores are noisy (the incumbent
scored 0.46–0.53 on different lineups), so the final search mean is used, not the best candidate:

| | hand-set start | tuned |
|---|---|---|
| postflop bluff read noise = a + b·f | −0.10 + 3.3·f | **−0.29 + 4.28·f** (f = 0.10 → 0.13, 0.20 → 0.56, 0.30 → 0.95) |
| preflop bluff read | 0 + 1.6·f | **0.10 constant** (the tuner switched the preflop read off) |
| call noise | 0.15 | 0.13 |
| heads-up risk floor μ | 15 | 17.4 (six seats keep 26.5) |
| raise margin (share of the pot a bet must gain over check/call) | 0.049 | 0.026 (bets a little more) |

**Validation (pre-registered in `results/e17/run_validate.sh`, new seeds 9701/9702): REJECTED.**
1,200 paired matches per field (600 heads-up); difference vs the live bot (E15b), ± = 95% CI:

| field | live bot | E17 | paired diff (pp) |
|---|---:|---:|---:|
| **class table** (challenger, V2, v1, nit, maniac) | 24.4% | 28.6% | **+4.2 ± 2.8** |
| class table, 5 games in a row (memory kept) | 23.3% | 29.8% | **+6.5 ± 3.0** |
| heads-up vs challenger | 27.8% | 44.3% | **+16.5 ± 4.6** |
| heads-up vs V2 | 15.7% | 43.7% | **+28.0 ± 4.1** |
| heads-up vs maniac | 30.8% | 47.8% | **+17.0 ± 4.6** |
| heads-up vs v1 | 86.2% | 84.8% | −1.3 ± 3.1 |
| heads-up vs nit | 99.5% | 97.8% | **−1.7 ± 1.0** |
| training pool + challenger | 44.1% | 47.2% | +3.2 ± 2.8 |
| legacy bots | 49.3% | 50.6% | +1.3 ± 2.8 |
| mixed pool | 50.3% | 48.8% | −1.6 ± 2.9 |
| **held-out families** (gen_lag, gen_passive, gen_eq1, gen_tilt) | 56.0% | 51.0% | **−5.0 ± 2.9** |

The rule asked for a gain on the class table (met) and no field with its whole CI below 0 (failed:
held-out families and heads-up nit). With the showdown correction (`apex_e17_sd`) the picture is the same
(live +4.8 ± 2.9, held-out −4.4 ± 2.8); it is not better than E17 anywhere. In the held-out field
the gain goes to gen_eq1 and gen_tilt (8.7 → 10.6% and 8.4 → 10.2% wins), bettors whose bets are fairly
honest at a middling frequency (implied noise 0.46–0.59 at f ≈ 0.2–0.26, where the tuned map says
0.57–0.82); E17 also busts more often there (44% → 49%). Likely reason (a hypothesis until the ablation):
it reads their value bets as bluffs and pays them off. The live bot stays in place. Next: an ablation
(`results/e17/run_ablation.sh`, new seed 9721) to find which of the three changes costs the held-out field.

**Ablation (pre-registered in `results/e17/run_ablation.sh`, seed 9721, 1,200 paired matches).** Each
change added alone to the live bot; difference vs the live bot:

| change | class table | held-out families | kept by the rule (live > 0, held-out CI not all below 0) |
|---|---:|---:|---|
| N: tuned bluff read | **+4.8 ± 2.7** | −1.7 ± 2.8 | yes |
| H: heads-up risk floor 17.4 | −0.3 ± 0.7 | −0.3 ± 1.2 | no |
| R: raise margin 0.026 | +0.2 ± 2.0 | −0.8 ± 1.9 | yes |
| all three (= E17) | +3.2 ± 2.6 | **−3.0 ± 2.8** | — |

The bluff read is the whole gain on the class table; the held-out cost is spread over the three changes
(roughly additive). The heads-up floor shows no gain at six seats (it only acts once heads-up). Candidate
**E17c** = live bot + N + R (`models/e17c_config.json`), validated on fresh seeds 9731/9732 with the same
rule (`results/e17/run_validate_e17c.sh`).

**E17c validation (seeds 9731/9732): REJECTED** (`results/e17/e17c/`). Difference vs the live bot:

| field | E17c − live bot (pp) |
|---|---:|
| class table / 5 games in a row | **+4.0 ± 2.9** / **+4.2 ± 3.1** |
| heads-up vs challenger / V2 | **+15.5 ± 4.1** / **+24.8 ± 4.4** |
| heads-up vs maniac | −0.7 ± 2.7 (E17 with the heads-up floor: +17.0) |
| heads-up vs v1 / nit | **−3.8 ± 3.2** / **−1.2 ± 1.1** |
| held-out families / legacy / mixed / pool + challenger | −0.4 ± 2.9 / +1.0 ± 2.8 / −2.8 ± 2.9 / +1.0 ± 2.8 |

Without the floor the held-out cost is gone, but so is the heads-up gain against the maniac (the
ablation was six seats only, where the floor never acts: a gap in the ablation design). The new cost is
heads-up against the two value bettors. Measured with the real cards (`results/e17/bet_honesty_hu.md`,
120 heads-up matches each), postflop bets when first to act:

| heads-up opponent | bet frequency f | implied noise (real) | tuned map says |
|---|---:|---:|---:|
| V2 | 0.35 | 0.97 | 0.95 |
| challenger | 0.34 | 0.94 | 0.95 |
| v1 | 0.13 | 0.30 | 0.27 |
| **nit** | **0.30** | **0.07** | **0.95** |

Heads-up the nit bets 30% of flops, because it only reaches a flop with strong hands, and its bets are
honest. Frequency alone calls it a bluffer. What separates the two: how many hands a player enters
the pot with (VPIP). A loose player who bets often bets air; a tight one who bets often bets value.
Next (E17d): fit the bluff read on frequency AND VPIP by maximum likelihood on the real-card rows of
16 bot types (`train/fit_bluff_read.py`, leave-one-type-out cross-validation), held-out families only
reported. Then validate on fresh seeds with the same rule.

**E17d fit (`train/fit_bluff_read.py`, `results/e17/fit_bluff_read.md`): VPIP does not help.** 118,000
opponent actions with the real cards (16 training types in six-, three- and two-seat games; the 4
held-out families only reported). Log-likelihood per action, leave-one-bot-type-out:

| bluff read of postflop raises | cross-validated | held-out families |
|---|---:|---:|
| fixed noise 0.10 (live bot) | −1.348 | −1.230 |
| tuned E17 map (CMA-ES on win rate) | −0.822 | −0.838 |
| constant (fitted) | −0.728 | −0.708 |
| **frequency** (fitted: sigmoid(−0.67 + 6.2·f)) | **−0.695** | **−0.691** |
| frequency + VPIP | −0.696 | −0.691 |
| frequency × VPIP | −0.698 | −0.692 |

Frequency is the useful signal; VPIP adds nothing (the stab bot is as tight as the nit and bluffs
constantly). Two more findings: (1) by likelihood, calls say much less than the tracker assumes (fitted
call noise 0.88; implied noise ≈ 1 for most types), and preflop raises are ~0.6 noise for everyone,
yet the win-rate tuner chose 0.13 and 0.10. The best-calibrated read is not the best-playing one
(the decision layer was tuned around the old ranges), so a calibrated read is not used without a
win-rate test. (2) The "unknown players look like bluffers" check, by observations behind f: the
read is right for v1 early (0.46 vs real 0.47) and for V2 and the challenger; only the nit is misread
(0.77 vs 0.17, 41 bets). The v1 heads-up cost does not come from the postflop read. No E17d candidate
was built: the remaining costs are small and their source is not identified.

### E17b — does Apex win more if it bluffs more, or less? (pre-registered, `results/e17/run_bluff.sh`)

Apex already bluffs: every bet size is scored with the chips it wins when everyone folds, from each
opponent's learned P(continue | price). New knob `continue_scale` multiplies that P(continue) when Apex
considers a bet (< 1 = assume more folds = more bluffs). Base = the live bot (the rule picked it after
E17c was rejected); seeds 9711–9713, paired, 1,200 matches (600 heads-up). Difference vs the base (pp):

| variant | class table | mixed pool | heads-up challenger | heads-up V2 |
|---|---:|---:|---:|---:|
| bluff a bit more (P(continue) × 0.85) | −1.2 ± 2.7 | −0.1 ± 2.9 | +0.7 ± 3.8 | +2.3 ± 3.6 |
| bluff a lot more (× 0.70) | **−4.8 ± 3.0** | **−9.1 ± 3.3** | **−4.7 ± 4.0** | **+8.0 ± 4.0** |
| bluff less (× 1.20) | **−3.8 ± 2.6** | −1.1 ± 2.7 | −1.2 ± 3.7 | **−4.3 ± 3.3** |
| bet more (raise margin 0) | −0.1 ± 2.4 | −0.6 ± 2.4 | +1.3 ± 2.8 | +1.3 ± 2.7 |
| bet less (raise margin 0.08) | **−2.7 ± 2.3** | −1.7 ± 2.2 | +0.2 ± 2.9 | −1.7 ± 2.2 |

Neither direction passes the rule (gain on the class table, no significant loss on the mixed pool): the
amount of bluffing that falls out of the opponent models is about right. Bluffing a lot more busts
10–13 pp more often and only pays against V2 heads-up (it folds to 41% of our bluffs).

With the real cards (`bench/leaks.py`, 300 class-table matches, `results/e17/bluff/leaks_live_*.md`),
Apex's postflop bets with real equity below 0.33 are 24% of its bets (3.2 per 100 hands). They win
without a showdown only 28% of the time (V2 folds to 39%, the challenger to 23%, v1 to none of 59). And
Apex believed it had 0.41 equity in those spots: most of them are not deliberate bluffs but misreads.

**Wrong bluffs** (`results/e17/run_wrong_bluffs.sh`, seed 9741, 300 matches each, `results/e17/bluff/wrong_*.md`):
the same bets split by what Apex believed when it bet:

| our bets with real equity < 0.33 | class table, live bot | class table, E17c | heads-up v1, live bot | heads-up v1, E17c |
|---|---|---|---|---|
| deliberate bluff (believed < 0.33): n, won without showdown, mean hand | 295, 35%, −155 | 362, 45%, −93 | 152, 6%, −35 | 141, 2%, −49 |
| "wrong bluff": believed it was value (≥ 0.50): n, won w/o showdown, mean hand | 252, 10%, **−272** | 180, 9%, **−484** | 270, 0%, −132 | 237, 0%, **−212** |

The costly bets are not the bluffs Apex means to make, but value bets into better hands. Deliberate
bluffs win the pot a third of the time on the class table, and more often with the bluff read (45%),
but never against v1 (it does not fold). Facing bets, the bluff read fixes the class-table misread
(believed vs real equity 0.30 vs 0.44 → 0.41 vs 0.43; chips given up by folds 803 → 362 per 100 hands,
lost by calls 129 → 487). Heads-up against v1 it makes Apex too optimistic: believed 0.37 vs real 0.26
(live bot 0.29 vs 0.26), 41% of its calls are bad (25%), calls lose 365 chips per 100 hands (150). v1's
"noisy" bets are draws, not random hands. The bluff read spreads a bettor's range uniformly over all
hands, which suits fold-equity bots (they bet air) but overrates our equity against semi-bluffers.
Possible next step (not done): a noise component shaped like draws instead of uniform.

## Failures and lessons

- **uint32 overflow in the first Apex build** (`np.where(cont, opp_scores, -1)`): every decision raised,
  and the bot silently played the safe fallback (check/fold). The arena showed 0 errors because the
  exception was caught inside the bot. Lesson: the bot now records the exception in `last_info`, and
  a test asserts that decisions do not hit the fallback path.
- **Zero-drift tournament utility was risk-seeking** (E4): P(first of 6) is convex in one's own stack
  unless the model knows we are better than the field. Lesson: a utility must include skill drift.
- **Fitted priors gave no gain** (E5): with 100 hands per match per-opponent data dominates quickly.
- **CFR push/fold equilibrium lost** to exploitative EV (E6), as expected against weak bots.
- **My η noise mixing hurt** against tight players (E7): mixing 20% uniform hands into a nit's range
  makes every marginal hand look good. Lesson: priors on noise must be small; learn it from showdowns.
- **Client review found a seat-losing bug** (fixed before any live use): an exception while handling
  one message (e.g. a malformed state) escaped the receive loop, which exits `async with connect()`
  and closes the socket — on this server that deletes the seat and its chips. Each message is now
  handled in isolation; `tests/test_client.py::test_poisoned_messages_never_close_the_socket`
  sends five malformed messages and checks the same socket still plays.
- **Guessed priors for rare situations are dangerous** (E8): a guessed 0.60 "continue when re-raised"
  made the bot 3-bet nits again (−9 pp). Rare situations never accumulate enough data inside a match,
  so their priors must come from data.
- **Human data (HF) as priors: −7.8 pp** (E9): the population matters more than the data volume.
  Hugging Face bot data (E16) also lost (−3.3 pp): those bots imitate humans.
- **Exploitability bug** in the first CFR report (negative values): the big blind's best response
  omitted the small blind's fold payoff. Fixed; convergence verified.
- **The first adaptive map lost where it was least needed** (E15 round 1): CMA-ES pushed μ to the
  floor (10) at aggressive tables, below anything E14 had shown to help. Bounds are part of the model;
  set them from the oracle data, not wide "just in case".
- **The results memory did not help** (E15, +0.2 ± 2.2 pp): realized chips/hand is too noisy and
  arrives later than the table read, which already contains the same information.
- **I over-read the series result** (final validation): "largest advantage where models carry over"
  was a guess; the per-match learning curve (E13) shows no memory effect. Lesson: claim a mechanism only
  with the experiment that isolates it.
- **The benchmark pool hid the biggest leak** (E17): against the 15 training types Apex wins 55%, so the
  misread of frequent bettors (believed equity 0.30 vs real 0.36 there, 0.33 vs 0.51 against the challenger)
  looked small. Two strong fold-equity bots (V2, the challenger) at the class table exposed it. Lesson:
  test against the real field, and measure decisions against the real cards, not only win rates.
- **A floor set from six-seat data hurt heads-up** (E15b → E17): μ ≥ 26.5 made Apex fold 94% to the
  maniac's all-ins heads-up (31% instead of 56%).
- **The ablation had a blind spot** (E17 → E17c): it tested each change at six seats only, where the
  heads-up floor never acts, so the floor was dropped, and with it the +17 pp heads-up gain against the
  maniac. Lesson: an ablation must cover every field where a component can act.
- **Best calibrated is not best playing** (E17d): the maximum-likelihood bluff read (calls and preflop
  raises ~0.6–0.9 noise) disagrees with the win-rate tuner (0.10–0.13). The rest of the bot was tuned
  around the old ranges. Lesson: a better-calibrated component still needs a win-rate test.
- **Two candidates rejected by my own rule** (E17, E17c): the bluff read is a large gain against the bots
  it was built for and a small loss against others. The rule (no field significantly worse) kept the live
  bot. Whether to trade the small losses for the class-table gain is the user's decision; the numbers
  are above.
- First Rust/C++ comparison was unfair (C++ had `-march=native`, Rust did not): Rust looked 30% slower;
  with equal flags it is 20% faster. Lesson: compare languages with equal optimization flags.

## Log
- 2026-12-02: Studied all branches of the 4 repos. Created this repo.
- 2026-12-02: Arena on the official engine + legacy adapters (16 tests). E1 baseline royale.
- 2026-12-02: Rust core (`apex_core`), C++ and CUDA ports, E2 language benchmark. HF survey.
- 2026-12-02: Apex bot v0 (RangeEV port on Rust core + showdown noise learning) running in the arena.
- 2026-12-02: E3–E7. Live client + real-server harness. Generated opponent families, prior fitting,
  CMA-ES trainer, GPU equity matrix + CFR+ push/fold (rejected), nit leak found and fixed.
- 2026-12-02: E8 re-raised situations, calling-station analysis, E9 HF priors (rejected). Live pytest.
  CMA-ES training started.
- 2026-12-02: client hardening (seat-loss bug fixed, fault-injection tests), large tables, E10 training
  (+6.0 pp vs V2), E11 samples, E12 endgame utility, final config frozen, held-out validation (Apex
  first in every field), final live test. All 44 tests pass.
- 2026-12-02 (Phase 7, second request): E13 no cross-match memory effect (series claim corrected);
  E14 oracle risk attitude per opponent type (+5.2 pp available); E16 Hugging Face bot-table priors
  −3.3 pp (not used); E15 table read → risk attitude, fitted on 5,400 and trained on 24,000 matches
  against 15 opponent types; round 1 n.s., E15b (floor) +2.1 to +4.4 pp on new seeds → adopted;
  final validation +5.5 to +12.2 pp vs V2; live test 2/3 wins; `train.review`, `docs/LEARNING.md`.
  All 54 tests pass.
- 2026-12-02/03 (Phase 8, third request): E17 diagnosis with the real cards (Apex reads fold-equity
  bettors' bets as strength), bet honesty per bot type, bluff read + heads-up floor, challenger seated in
  the arena, every game recorded and reviewed automatically (game book + postmortem). CMA-ES tuning;
  validation rejected E17 (held-out −5.0 pp) and E17c (heads-up v1/nit), so the live bot is unchanged.
  Ablation, maximum-likelihood fit (VPIP adds nothing), bluff experiment E17b (more or less bluffing both
  lose), wrong-bluff analysis (misread value bets are the costly low-equity bets). All 60 tests pass
  (live test on the official server included).
