# How Apex works

Apex is an **exploitative Bayesian bot**: it keeps a probability distribution over every
opponent's cards and habits, simulates thousands of showdowns, and picks the action with the
highest expected value — measured either in chips or in probability of winning the match.
Each piece below lists the experiment (PROGRESS.md) that justifies it.

## 0. Life of one decision

```
state message ──► tracker (what did everyone do since the last message?)
                    ├─ opponent model update (frequencies, continue curve)      §2
                    └─ range update (Bayes' rule on 1326 hands)                  §3
your turn ──────► ranges ──► Rust Monte Carlo: deal opponents' hands from their ranges,
                             complete the board, score every hand (2,000 samples)   §4
              ──► for every action (fold / check / call / 5 raise sizes / all-in):
                  per-sample outcome incl. who folds to that size                 §5
              ──► value = mean chips, or mean P(win match) of the resulting stacks  §6
              ──► best action ──► legality guard ──► send                         §7
```
Typical latency: **1 ms** chip-EV, **~11 ms** with the tournament utility (p99 25 ms; server limit 5 s).

## 1. Knowing what happened (tracker)

The server sends a full table snapshot after every event, but its `last_action` is overwritten
by `payout` when an action ends the hand, so the only complete record is the *difference*
between snapshots. The tracker (from RangeEV) replays the betting in seat order from changes in
each player's street bet, fold flag and chips (`contribution = starting_stack + profit_loss − stack`),
including street transitions and hands that end before we see the table again. Showdown
snapshots reveal non-folded hands; those are used to check the opponent model (§2).

## 2. Opponent model (Bayesian)

Per opponent ID (kept across matches — IDs persist when the instructor restarts):

- **Aggression frequencies**, Beta posteriors, in 4 situations: preflop unopened, preflop facing a
  raise, postflop no bet yet, postflop facing a bet. Prior = "typical bot", strength 8 hands.
- **Continue curve** `P(continue | price) = sigmoid(α − 5·(price − 0.33))`, price = to_call/(pot+to_call),
  α fitted per opponent by MAP (Gaussian prior) with Newton's method — every observation informs
  every bet size.
- **Re-raised situations** (E8): a player who has *already bet or raised this street* and is raised
  again gets separate models (`pf_reraised`, `post_reraised`). Applying a player's general continue
  rate to his betting range made raising a bettor look profitable. These spots are rare inside one
  match, so their priors come from data: fitted on 1,000 recorded matches, bettors continue
  **94% preflop / 99% postflop** when raised.
- Population priors can be fitted from recorded matches (`train/fit_priors.py`, empirical Bayes).
  For the common situations they did not change results (E5: per-opponent data dominates within a
  match); for the rare re-raised situations they are essential (E8).
- Hugging Face hand histories (Pluribus, HandHQ) were converted into the same statistics
  (`train/hf_priors.py`): humans fold to postflop bets ~60% of the time, our bot population ~11%.
  Using them as priors cost 7.8 pp (E9) — the right data is data from the actual opponents.

## 3. Ranges (Bayes' rule on 1326 hands)

Each opponent's range is a weight per two-card hand. After each action:
`new weight = old weight × P(action | hand)`, with the model "a player who takes an action with
frequency f takes it with the strongest f of his hands" (soft cut + 10–15% noise floor).

Corrections found by measurement (E7, the nit leak — 7% → 41% win rate vs 5 nits; E8 → 60%):
- **Preflop thresholds use absolute strength.** Frequencies are measured mostly from first actions
  (full ranges), so "continues 5% vs a raise" means *the top 5% of all hands*. Applying it to an
  already-narrowed range (RangeEV) makes a nit fold 95% of its premiums to a 3-bet.
- **Cut softness ≤ f/3.** A fixed 0.06-percentile blur turned a 6% range into ~15%.
- **Each frequency is applied in the conditioning it was measured in**: first responses preflop
  on absolute strength, responses after one's own bet (re-raised) relative to the betting range.

Hand order: preflop by all-in equity vs a random hand; postflop by made-hand percentile on the
board plus flush/straight-draw bonuses (Rust `board_strength`).

**The bluff read (E17).** The noise floor is not fixed any more. Measured with the real cards, bots that
bet or raise often (V2, the challenger, random and "stab" bots) do it with nearly random hands, and bots
that bet rarely (nit, v1) do it with strong ones. So the noise of each opponent's raise depends on how
often HE raises in that situation, f (learned every hand):

    P(raise | hand at percentile u) = noise * f + (1 - noise) * [u in the top f],   noise = clip(a + b*f)

with separate (a, b) preflop and postflop, trained by CMA-ES (`train/tune_noise.py`). If his raises are
random, his checks and calls do not deny strong hands either, so their caps shrink by (1 - noise).
Optionally (`learn_noise`) every showdown corrects it: the hands he bet with are checked against the
range held at that moment, L(noise) = noise*f + (1 - noise)*[hand in the top f], with the frequency read
as the prior (worth `noise_strength` showdowns).

Status: implemented and switchable (`noise_map` in a config; `models/e17_config.json`,
`models/e17c_config.json`), **not in the live config**. It wins +4 pp at the class table and +15 to +28 pp
heads-up against the challenger and V2, but the pre-registered validations found small losses against
value bettors heads-up (v1, nit) and, with the heads-up floor, against unseen bot families
(PROGRESS.md, E17). The uniform noise assumes a bettor's non-value bets are random hands. That holds
for fold-equity bots (air), but semi-bluffers bet draws, so against them it overrates our equity. A
VPIP term was fitted by maximum likelihood and adds nothing (`train/fit_bluff_read.py`).

## 4. Monte Carlo showdowns (Rust core)

`apex_core.simulate` deals each opponent a hand from his weighted range (whole-tuple rejection
for exact card removal), completes the board and scores all hands with a bit-parallel evaluator
(10.8 ns per 7-card hand, bit-identical to the official engine on 10M hands, E2). Every sample is
kept, not just the equity, so one sample set prices every bet size.

## 5. Expected value of each action

Relative to folding now (chips already in the pot are sunk):

| action | value in sample s |
|---|---|
| fold | 0 |
| check | R · share_s · pot |
| call | r · share_s · (pot + call) − call |
| raise to T | if every opponent folds in s: + pot; else R · share_s(callers) · (pot + our add + callers' adds) − our add |

Opponent i continues in sample s iff his sampled hand is above `1 − c_i(price_i)` in his range
(preflop: in absolute strength). `R` = realization factor (share of equity actually realized
on later streets; 1 on the river or all-in). Raise sizes: 0.5, 0.75, 1, 1.5, 2.5 × pot and
all-in — but **all-in only when the effective stack ≤ 25 bb preflop or our stack ≤ 1.5 × pot
postflop** (E4: +4.3 pp; the shoves were losing chips too). A raise must beat the best passive
option by 2% of the pot (protects against Monte Carlo noise).

## 6. Tournament utility (optional)

Winner-take-all: maximize P(finish with the most chips), not chips. Model ("Gaussian race"):
`final_i = stack_i + μ_i·H + σ·√H·Z_i`, H = hands left; `W = E_z[Π_j Φ((s_me + μ_me·H + σ√H·z − s_j − μ_j·H)/(σ√H))]`
by 24-point Gauss–Hermite quadrature. σ = 200 chips/√hand fitted by maximum likelihood on 292k
simulated states. Each sample's outcome (including which opponent takes the pot) becomes a stack
vector; the action value is the mean W.

Lesson (E4): without drift the utility is *risk-seeking* (being first of 6 is convex in your
stack) and lost 4 pp. With our skill drift μ_me (and each opponent's observed chips/hand, shrunk)
it becomes risk-averse when we are the stronger player: μ_me = 40 trades chips for wins
(+1.8 pp, E4b). μ_me and σ are tuned by training (§8).

### 6b. The risk attitude adapts to the table (E14, E15)

μ_me is the bot's expected edge at *this* table, and it decides how much risk is worth taking: a big
edge means avoid all-in coin flips and win slowly; no edge means fight for every pot. E14 measured
that the best μ ranges from 26.5 (V2, RangeEV, LAG and maniac tables) to 80–130 (calling stations,
passive bots), worth up to +23 pp at a single table. So μ is computed from the **table read**,
the average over the opponents still in the match of their learned style numbers (`apex/adaptive.py`):

`μ = clip(0.6 + 189·VPIP − 400·PFR + 108·(bet when checked to) − 270·(raise unopened), 26.5, 150)`

Loose-passive tables (high VPIP, few raises) give a high μ, so the bot plays cautiously. Raise-happy
tables hit the floor, the E10 value. The coefficients were trained by CMA-ES on 24,000 matches against
15 opponent types (half the tables homogeneous, half mixed; `train/tune_mu.py`), starting from a
regression of the bot's chips/hand on the table read (`train/fit_mu.py`). Early in a match the
style numbers sit at their priors, so μ starts near the floor and moves as the opponents act; with
saved models, it starts the next match already informed. Validated on new seeds against the fixed-μ
bot: held-out families +4.4 ± 2.4 pp, existing bots +3.2 ± 1.7, mixed +2.1 ± 1.7 (PROGRESS.md E15b).

The client also keeps our own chips/hand per set of opponents across matches
(`ResultsMemory`, `models/opponents-ID.results.json`). Blending it into μ (`results_hands`) was
measured at +0.2 ± 2.2 pp, so it is off.

## 7. Never lose the seat (client)

On this server a dropped connection deletes the player and its chips. The client: decision in
a worker thread (WebSocket pings keep flowing), hard 3 s budget then a safe action, a rejected
action is followed immediately by check/fold (no 5 s wait), every exception caught, reconnect
with backoff, JSONL log of every message, opponent models saved after every hand. The legality
guard enforces min-raise, stack limits, the short-all-in reopen rule and no raise against
only all-in players; 0 illegal actions in every benchmark.

## 8. Training (parallel tournaments)

`train/tune.py`: CMA-ES over 10 parameters (realization factors, position bonus, raise margin,
all-in thresholds, utility σ/μ/opponent-drift weight). Each generation, all candidates play the
same matches (common random numbers) against the training population — 12 existing bots, 3
generated families, and copies of Apex (self-play) — on all 20 cores; the score is tournament
win rate. Validation uses held-out families and new seeds only.

### The trained configuration (`models/final_config.json`; the E10 version is `models/final_config_v1.json`)

| parameter | hand-set | trained (E10) | meaning |
|---|---|---|---|
| realization preflop / flop / turn | 0.90 / 0.93 / 0.96 | **0.77 / 0.78 / 0.84** | share of equity a passive line realizes |
| position bonus | 0.03 | 0.00 | |
| raise margin | 0.02 × pot | 0.049 × pot | a raise must beat calling/checking by this much |
| preflop all-in considered at ≤ | 25 bb | 26.9 bb | |
| postflop all-in considered if stack ≤ | 1.5 × pot | **0.5 × pot** | almost never stack off postflop by choice |
| utility σ / μ_me / opponent-drift | — | 188 / 26.5 / 0.08 | moderately risk-averse tournament utility |
| μ_me from the table read (E15) | — | 26.5 … 150, §6b | cautious only at tables it reads as soft |

Result: 49.6% win rate on the standard pool, **+6.0 ± 2.6 pp vs V2** (paired), and the tournament
utility contributes +2.6 pp over chip EV with the same parameters while winning fewer chips.

## 9. What was tried and rejected (with numbers in PROGRESS.md)

| idea | result |
|---|---|
| Zero-drift tournament utility | −4.1 pp (risk-seeking) |
| Population priors from data | ±0 (per-opponent data dominates) |
| η noise mixing into ranges | hurts vs tight players (E7) |
| CFR+ heads-up push/fold equilibrium | −2.9 pp vs exploitative EV at 10 bb (E6) |
| Priors from Hugging Face human / Pluribus hands | −7.8 pp (E9): a different population |
| More Monte Carlo samples (500 / 2,000 / 8,000) | identical results (E11): the opponent model, not sampling noise, limits decisions |
| Utility only in the last 15/30 hands | +0.4 pp (E12); the always-on tuned utility is better (+2.6 pp) |
