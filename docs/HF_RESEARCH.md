# Hugging Face and open poker data: what exists and what we use

Survey done 2026-12-02 through the Hugging Face API (`/api/datasets?search=…`, `/api/models?search=…`
for poker, holdem, texas, nlhe, pluribus, gto, phh, acpc, slumbot, cfr), dataset cards, the
datasets-server, GitHub and Zenodo. Sizes, licenses and evaluation numbers are **as stated on the
cards/APIs on that date**; nothing here was independently re-measured unless marked.

## Bottom line

**No dataset or model on Hugging Face matches our game** (6-max, 50 big blinds, 100-hand matches,
weak bot opponents). Everything is 100bb or 200bb, mostly heads-up, and played by humans, solvers or
LLMs. So data can only help as *priors* and *baselines*, and every use must be proven in our arena
against held-out opponents (see PROGRESS.md for the experiments).

## Most relevant datasets

| Dataset | Size | Content | License | Use for us |
|---|---|---|---|---|
| [takara-ai/poker_hands](https://huggingface.co/datasets/takara-ai/poker_hands) | 21.6M hands, 1.28 GB parquet | PHH-format hands: 21.6M HandHQ online NLHE (2009, 25NL–1000NL), 10,000 Pluribus 6-max hands, 83 WSOP hands | CC-BY-4.0 | **Population priors**: VPIP/PFR/aggression/fold-to-bet base rates and bet-size distributions for 6-max |
| [RZ412/PokerBench](https://huggingface.co/datasets/RZ412/PokerBench) | 574k rows, 724 MB | Solver-labelled decisions; 6-max preflop (61k) and heads-up-pot postflop (510k), 100bb, one action per spot | Apache-2.0 | Preflop **baseline chart** (GTO-ish opening/3-bet frequencies by position) |
| [optimatechlabs/signed-poker-hands-10m](https://huggingface.co/datasets/optimatechlabs/signed-poker-hands-10m) | ~10M hands, 1.39 GB | Synthetic 5-bot table, full hole cards and actions, VPIP 17–42% | CC-BY-4.0 | Possible value-net / opponent-type pretraining (coarse bots) |
| [waltgrace/poker-bot-sim-1.5M](https://huggingface.co/datasets/waltgrace/poker-bot-sim-1.5M) | 1.5M hands, 12 MB | Heads-up hands of TAG, LAG, Nit, CallingStation, EquityBot, ExploitBot | MIT | Opponent-archetype classifier experiments |
| [chrystians/poker-holdembench](https://huggingface.co/datasets/chrystians/poker-holdembench) | ~52k decisions | HU duplicate matches, LLMs vs scripts | MIT | Evidence only: a ~30-line Monte Carlo equity script beat every LLM it played enough hands against |
| [dannyobito/arena-pokerkit-hands](https://huggingface.co/datasets/dannyobito/arena-pokerkit-hands) | 500 hands | 6-max, 10/20 blinds, AI agents | CC-BY-4.0 | Too small; format close to ours |

Outside HF: [uoftcprg/phh-dataset](https://github.com/uoftcprg/phh-dataset) (MIT repo; Pluribus
10k hands in the repo, full 13.9 GB set incl. 36M HandHQ hands and ACPC logs on Zenodo, CC-BY-4.0),
the [IRC Poker Database](http://poker.cs.ualberta.ca/irc_poker_database.html) (~10M play-money hands
1995–2001, ~1 GB, mostly limit, no stated license).

## Models

| Model | What | Verdict |
|---|---|---|
| neopolita/TexasHoldEm-Llama-3.2-1B-Instruct, YiPz/llama3-8b-pokerbench-sft, ianlee1996/pokerbench-qwen3-14b-*, jevonmao/llama31-8b-poker-mix | LLM fine-tunes on PokerBench / GTO Wizard labels | Not used: trained to imitate 100–200bb solver labels (not to exploit weak bots), 55% postflop accuracy for the 1B model, large ones risk the 5 s limit. One paper title: "Beats the Benchmark but Loses the Game" |
| predbrad/Genaro-poker (0.6B/1.7B) | Qwen3 fine-tune on search-solver labels | Not used: special prompt format, ±59 bb/100 error bars on its live result |
| rriviere/pokerpath-lab-preflop | RandomForest on PokerBench preflop | Possible preflop baseline; we can derive the same from PokerBench directly |
| Alisson990/poker | PPO self-play transformer | Unverified strength; at most a sparring opponent |
| ThreeSixNine/poker-risk-engine | Monte Carlo equity + thresholds script | Looks like a typical student bot: a good **stand-in opponent** design |

No Deep CFR / Pluribus-style 6-max NLHE checkpoint exists on HF.

## Results (PROGRESS.md E9, E16)

| prior source | win rate vs default priors (2,400 paired matches) |
|---|---|
| Pluribus + pros, `takara-ai/poker_hands` | **−7.8 ± 2.3 pp** |
| bot table, `optimatechlabs/signed-poker-hands-10m` | **−3.3 ± 2.1 pp** |
| our own recorded bot matches (E5, E8) | ±0 (E5), and the fitted re-raise priors were essential in E8 |

Both Hugging Face populations fold to bets about half the time; tournament student bots continue
about 90% of the time. Priors from them make Apex bluff into players who call. Not used.

## Decision (initial, before the experiments)

1. Download `takara-ai/poker_hands` (6-max NLHE subset + Pluribus) → fit population priors for the
   Bayesian opponent model; test against the hand-set priors on held-out opponents.
2. Download PokerBench preflop CSVs → build a preflop baseline table; test as the "unknown opponent"
   preflop prior and as an opponent family in the training population.
3. Do **not** make an LLM the policy. Keep the search/EV engine; use data only where a benchmark shows
   a gain.
