# Research notes: which poker AI techniques fit this tournament

The setting decides everything: **6 players, 50 big blinds, 100 hands, winner-take-all,
opponents are other students' bots, 5 s per decision, a chip-carrying match that often ends
early when one player has collected everything.** Below, each family of methods: what it is,
what it would need here, and what we do with it. Claims about our setting are tested in
PROGRESS.md; nothing here is adopted without a benchmark.

## 1. Counterfactual Regret Minimization (CFR, MCCFR, Deep CFR)

*What:* iterative self-play that minimizes counterfactual regret at every information set; the
average strategy converges to a Nash equilibrium in two-player zero-sum games (Zinkevich et al.
2007). Monte Carlo CFR (Lanctot et al. 2009) samples chance/opponent actions so each iteration
is cheap; external-sampling MCCFR is the standard. Deep CFR (Brown et al. 2019) replaces tables
with neural networks. Pluribus (Brown & Sandholm 2019) used MCCFR blueprints + real-time search
for 6-max NLHE.

*Fit here:*
- With more than two players an equilibrium is not guaranteed to exist in a useful sense, and
  even Pluribus' blueprint took ~12,400 CPU core-hours plus search. A full 6-max 50bb blueprint
  is out of reach and, more importantly, **an equilibrium does not exploit weak bots** — and weak
  bots are where the chips are (E1: calling stations and maniacs lose 80–350 bb/100).
- Where CFR *is* tractable and relevant: **short-stack push/fold** (each player only shoves or
  folds; 169 hand classes; heads-up or 3-way). Our stacks do get short after losses.

*What we do:* MCCFR for heads-up push/fold on GPU-computed equity matrices, used as a
short-stack module only if it beats the exploitative EV engine in the arena (Phase 4).

## 2. Bayesian opponent modeling (adopted — core of the bot)

*What:* keep a probability distribution over each opponent's private cards (a "range") and
over their behavioural tendencies, and update both with Bayes' rule after every observed
action (Billings et al. "Poki"; Southey et al. 2005 "Bayes' Bluff"; Ganzfried & Sandholm 2011).

*Fit here:* ideal — 100 hands per match, persistent opponent IDs across matches, and opponents
whose behaviour is far from equilibrium. Our implementation (from RangeEV, extended):
- Beta posteriors for aggression frequencies, Bayesian logistic regression for P(continue|price);
- 1326-combo ranges narrowed by a soft "top-f of the range" likelihood with a noise floor;
- **new:** a per-opponent noise posterior learned from showdown reveals (mixture model);
- **new:** empirical-Bayes population priors fitted from recorded matches (`train/fit_priors.py`),
  so a new opponent starts from how bots in this population actually behave (E5).

## 3. Game-tree search

*What:* look ahead over future actions and cards. Options: expectimax with opponent models
(Billings et al. 2004 "Vexbot"), Monte Carlo tree search with opponent models (Van den Broeck
et al. 2009), depth-limited subgame solving (Brown et al. 2018, Pluribus).

*Fit here:* our decision is a **one-step search over simulated showdowns**: for every action
and thousands of sampled opponent hands/boards it computes the chip (or tournament-utility)
outcome, including who folds to each bet size. Multi-street effects enter through realization
factors, which are tuned by training rather than guessed. Deeper rollouts are a possible
extension; they will be kept only if they win in the arena — more computation is not assumed
to be better.

## 4. Reinforcement learning

*What:* learn a policy from reward by self-play: policy gradient/PPO agents, NFSP (Heinrich &
Silver 2016), ReBeL (Brown et al. 2020).

*Fit here:* training a full NLHE policy from scratch needs billions of hands and tends to
overfit to its training opponents; the HF survey found no 6-max/50bb model to start from.
RL is used where it is efficient: **black-box policy optimization of the bot's parameters
(CMA-ES) directly on the true objective, tournament win rate**, with parallel tournaments
on all cores, self-play copies in the population, and held-out opponent families for
validation (`train/tune.py`). This is evolution-strategy RL on a low-dimensional policy.

## 5. Tournament (winner-take-all) theory

*What:* in tournaments, chips are not utility: ICM (Malmuth–Harville) for payout structures,
and for winner-take-all with skill differences, risk aversion grows with one's edge.

*Fit here:* E1 shows it directly — RangeEV out-earns nit in bb/100 but wins fewer matches
because it busts more. We model P(finish first) with a Gaussian race between stacks
(σ fitted by maximum likelihood on 292k simulated match states) and choose actions by the
expected win probability of the resulting stacks (`apex/tournament.py`, E4).

## References
- Zinkevich, Johanson, Bowling, Piccione (2007). Regret Minimization in Games with Incomplete Information. NIPS.
- Lanctot, Waugh, Zinkevich, Bowling (2009). Monte Carlo Sampling for Regret Minimization in Extensive Games. NIPS.
- Brown, Lerer, Gross, Sandholm (2019). Deep Counterfactual Regret Minimization. ICML.
- Brown & Sandholm (2019). Superhuman AI for multiplayer poker. Science.
- Brown, Bakhtin, Lerer, Gong (2020). Combining Deep RL and Search for Imperfect-Information Games (ReBeL). NeurIPS.
- Billings, Davidson, Schaeffer, Szafron (2002). The challenge of poker. Artificial Intelligence.
- Southey et al. (2005). Bayes' Bluff: Opponent Modelling in Poker. UAI.
- Van den Broeck, Driessens, Ramon (2009). Monte-Carlo Tree Search in Poker using Expected Reward Distributions. ACML.
- Heinrich & Silver (2016). Deep Reinforcement Learning from Self-Play in Imperfect-Information Games.
- Hansen (2016). The CMA Evolution Strategy: A Tutorial.
