# How Apex learns — from opponents, from its own results, from training, and from data

This page answers four questions: does the bot learn the other players' behavior, does it learn
from a match it lost, is it trained against many types of opponents, and can it learn from
Hugging Face? Every answer is backed by an experiment in [`PROGRESS.md`](../PROGRESS.md).

## 1. It learns every opponent's behavior, every hand (E3–E8)

Nothing about an opponent is assumed to be fixed. For each opponent ID the bot keeps a Bayesian
model (`apex/opponents.py`) and updates it from every action it sees, whether the bot wins or
loses the hand:

| what it learns | how | used for |
|---|---|---|
| how often the player raises first in, re-raises, bets when checked to, raises a bet | Beta posterior per situation | how strong his range is after each action |
| how often he continues (calls or raises) against each bet size | Bayesian logistic curve P(continue \| price) | fold equity of each of our bet sizes |
| what he does after he has already bet and gets raised | separate models (E8) | not bluffing players who never fold |
| which hands he shows down | each showdown is checked against the range the model predicted | correcting ranges |

Every decision is then the **best response to those models**: the bot simulates thousands of
showdowns against the hands each opponent can have, and picks the action and bet size with the
highest expected value. There is no fixed "technique per opponent type". The style is learned as
numbers, and the decision follows from them. That is how it plays differently against each style:

| opponent style | what the learned model says | what the best response does |
|---|---|---|
| calling station | continues ~90% vs bets | bets big for value, never bluffs |
| nit | folds to raises, raises only premiums | steals blinds, folds to his raises |
| maniac | raises most hands | calls and traps with medium hands |
| tight-aggressive bot (V2) | balanced | plays close to equity |

The models are saved after every hand (`models/opponents-YOUR-ID.json`) and reloaded after a
restart, so the next match starts with what was learned.

**Measured limit (E13):** in 5-match series against the same opponents, the win rate is flat
from match 1 to match 5 (51%, 54%, 51%, 50%, 49%). The models converge within one match (a
100-hand match gives each opponent's model dozens of observations), so memory adds little
*about the opponents*.

## 2. It learns from wins and losses: the risk attitude per table (E14, E15)

What the bot did not learn before is **how much risk to take at this table**. The tournament
utility (it maximizes the chance of finishing first, not chips) needs one number: how many
chips per hand the bot expects to win here (its edge, μ). With a large edge, the right play is to
avoid all-in coin flips and win slowly. With no edge, it must take its chances.

E14 measured this directly: against calling stations the best μ wins **95% instead of 72%**;
against maniacs or V2, the same μ drops the win rate to ~1%. No single value is right for every table.

So the bot now learns its edge at each table from two sources (`apex/adaptive.py`):

1. **The table read.** It averages the opponents' learned style numbers (VPIP, preflop raise
   rate, aggression when checked to, …). A model trained on 5,400 matches against 15 opponent
   types (`train/fit_mu.py`, `train/tune_mu.py`) maps them to the expected edge. Loose, passive
   tables mean a big edge, so the bot plays cautiously. Tight-aggressive and maniac tables mean a
   small edge, so it fights for pots.
2. **Its own results** (`results_hands`). It remembers how many chips it won or lost against
   each set of opponents across matches (`models/opponents-YOUR-ID.results.json`) and blends that
   with the table read. A lost match is evidence that its edge there is smaller.

Measured on new seeds against the same bot with a fixed risk attitude (PROGRESS.md E15/E15b):

| field | adaptive | fixed | paired difference |
|---|---|---|---|
| opponent families never used in training | 54.2% | 49.8% | **+4.4 ± 2.4 pp** |
| the 12 existing bots | 49.7% | 46.5% | **+3.2 ± 1.7 pp** |
| all 19 opponent types mixed | 49.5% | 47.4% | **+2.1 ± 1.7 pp** |
| 5 calling stations | 96.5% | 80.0% | +16.5 |
| 5 passive bots (never trained against) | 81.5% | 69.0% | +12.5 |

The table read is switched on in `models/final_config.json`. The second source (our own results)
was measured at +0.2 ± 2.2 pp, so it stays off: the table read already knows what the results
would say, and it knows it sooner. The first version let μ drop below the fixed value at
aggressive tables and lost there. E14 shows that never helps, so μ now has a floor at the fixed value.

## 3. It is trained against many types of opponents (E10, E15)

| training | opponents | what is trained |
|---|---|---|
| E10 CMA-ES, 26,400 matches | 12 existing bots, 3 generated families (each instance has random parameters, so endless variety), copies of itself (self-play) | 10 decision parameters |
| E15 CMA-ES | 15 opponent types, half of the tables are 5 copies of one type, half mixed | the table read → risk attitude map |

Four generated families (`gen_lag`, `gen_passive`, `gen_eq1`, `gen_tilt`) are **never** used in
training. They test whether what was learned works on opponents the bot has never seen.

## 4. Hugging Face: can it learn from it? (E9, E16)

It can read the data. `train/hf_priors.py` reads `takara-ai/poker_hands` (Pluribus, online
humans) and `train/hf_bots.py` reads `optimatechlabs/signed-poker-hands-10m` (a 5-bot table with
every hole card). Both licenses allow use. But every way of using it measured so far made the bot
**worse**:

| data | win-rate change |
|---|---|
| Pluribus + pros as opponent priors | −7.8 ± 2.3 pp |
| Hugging Face bot table as opponent priors | −3.3 ± 2.1 pp |

Why: those players fold to a bet about half the time, while student bots continue about 90% of
the time. Priors from them make the bot bluff into players who never fold. No dataset on
Hugging Face describes bots like the ones in a class tournament. Pretrained Hugging Face poker
models are LLMs that imitate 100-big-blind solver answers. They are too slow for the 5 s limit
and are not built to exploit weak bots. Details: [`HF_RESEARCH.md`](HF_RESEARCH.md).

**The data that helps is data about the real opponents.** If you have logs of matches against
the tournament bots:

```bash
python -m train.replay logs/*.jsonl --out models/opponents-YOUR-ID.json   # their models, ready for match 1
python -m train.fit_priors logs/*.jsonl --out models/priors.json          # priors for unseen bots
python -m train.review models/opponents-YOUR-ID.json                      # what the bot learned about each
```

## 5. Every game is recorded, reviewed and fed back (E17)

| what | where | when |
|---|---|---|
| every message the server sent and every action we sent | `logs/ID-time.jsonl` | live, line by line |
| one record per finished game: players, final chips, place, won/lost, the bot's read of every opponent | `logs/games-ID.jsonl` | at the end of each game |
| a review: where our chips went, how often we folded to each opponent's bets, the bluffs each one showed, our biggest losing hands | `logs/reviews/ID-time-gameN.md` | right after each game (separate low-priority process) |
| what was learned about each opponent (style, bet frequencies, showdown evidence about his bluffs) | `models/opponents-ID.json` | after every hand; reloaded after a restart |

So a lost game is not wasted: every hand of it updates the opponent models that the next game
starts from, and the review says in plain numbers why the game was lost. All files are private
(git-ignored): they describe other teams' bots.

```bash
python -m train.review models/opponents-YOUR-ID.json          # what it learned about each opponent
python -m train.postmortem logs/YOUR-ID-*.jsonl --out logs/reviews   # (re)write the reviews
python -m train.replay logs/*.jsonl --out models/opponents-YOUR-ID.json   # rebuild the models from logs
```

## 6. Bluffs: reading the opponents' bluffs, and making our own (E17)

**Why it still lost.** Judged against the real cards (arena only), Apex misread one kind of opponent:
bots that bet whenever folds pay, whatever their cards (V2 and the CSC 4444 challenger). Facing their
postflop bets it believed it had 33% equity, but it really had 51%, so it folded hands that were
ahead. Heads-up it won 24% vs the challenger and 19% vs V2.

**The bluff read.** For each opponent and situation, the bot can now ask how often this player makes
this bet. Measured over 19 bot types, players who bet often mostly bet nearly random hands, and players
who bet rarely bet strong hands. So a bet from a frequent bettor barely changes the bot's estimate of
his hand, while a bet from a nit still means strength. Showdowns can correct it (`learn_noise`).

Result: +4 pp at the class table, and heads-up +15 pp against the challenger and +25 pp against V2.
But it costs a little against honest bettors heads-up. Heads-up, a nit bets often after the flop
because it only gets there with strong hands, and v1's extra bets are draws, not random hands. Two
pre-registered validations rejected it, so **the live bot does not use it**
(`models/e17_config.json` and `models/e17c_config.json` hold it). PROGRESS.md (E17) has the numbers.

**Our own bluffs.** Apex already bluffs: every bet size is scored with the chance that each opponent
folds, learned per opponent, so it bluffs players who fold and rarely bluffs calling stations. We tested
bluffing more and less (E17b): assuming 30% more folds loses 4.8 pp at the class table and 9.1 pp in the
mixed pool, and assuming 20% more calls loses 3.8 pp. Small changes do nothing. The amount it bluffs now is
about right.

**Wrong bluffs.** Judged by the real cards, most of Apex's losing low-equity bets are not bluffs it
meant to make. They are value bets into better hands: it believed it had 67% equity and had 15%. These
lose about twice as much per hand as its deliberate bluffs, which win the pot a third of the time at
the class table. Against v1 no bluff works: it never folds. Fixing the misread value bets is the open
problem, not bluffing more.

## What "learning" does not mean here

The bot does not retrain a neural network between matches, and it does not copy moves from a
dataset. In a 100-hand match, the fastest learning comes from a probabilistic model with a few
numbers per opponent, updated after every action. Deep reinforcement learning needs millions of
hands per opponent; a Bayesian model needs dozens. Bigger offline computations were measured and
did not help: more Monte Carlo samples (E11), a game-theory push/fold equilibrium (E6), and
human data (E9).
