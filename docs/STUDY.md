# Study of the existing repositories

All four repositories were cloned read-only (every branch) before any code was written.
Nothing in them was modified.

| Repo | Branches | What it is |
|---|---|---|
| `binaya07/ai-poker-server` | master, ui-fixes, config-ui-updates, engine-updates, frontend-work | **Official competition server** (FastAPI + WebSocket). Never modified. |
| `MatinEsmaeili00/CSC4444GroupProject` | main, testing, Indi's-Monte | Team bot v1: Monte Carlo equity vs random hands + pot-odds thresholds; 9 test opponents (`testing` branch) |
| `MatinEsmaeili00/poker-simulator` | main, bot-v2-improvements | Offline simulator on the official engine; **Bot V2** on `bot-v2-improvements` |
| `MatinEsmaeili00/poker-range-ev-bot` | main | **RangeEV** bot: Bayesian 1326-combo ranges + EV with per-sample fold equity |

## 1. Official server (`master` @ `0382d60`)

### Settings (`config.toml`)
`turn_timeout_seconds=5, starting_stack=1000, small_blind=10, big_blind=20, max_hands=100, max_players=6`.
So every match starts **50 big blinds deep**, no antes, blinds never increase.

### Match rules
- Chips carry between hands. A player with 0 chips sits out (`reset_for_hand` marks them folded and deals no cards).
- Match ends after `max_hands` settled hands **or** when fewer than two players have chips.
- **Highest chip total wins** the match (README). So the objective is *P(1st place)*, not chip EV.
- Restart match keeps connected seats, resets stacks and `hand_number` to 0. Opponent IDs persist,
  so what we learn about an opponent carries over to later matches.

### Protocol (WebSocket `/ws`)
- Join: `{"type":"join","player_id":ID,"name":NAME}` (name truncated to 24 chars).
- Server sends `{"type":"state","payload":snapshot}` after **every** accepted action, deal, and payout,
  to every bot (each sees only its own hole cards; non-folded hands are revealed at `SHOWDOWN`).
- Act: `{"type":"action","action":"fold|check|call|bet|raise","amount":INT}`. `amount` = **total street bet**.
- Submitter gets `action_result` (`ok` true/false). Errors: `{"type":"error","message":...}`.
- `last_action` in each snapshot names the latest event (`deal`, `check`, `call`, `raise`, `fold`, `payout`,
  with `timeout` marker when the server auto-acted).

### Betting rules that bots get wrong
- `bet` only when `current_bet == 0`; `raise` works for both.
- Full raise target `>= current_bet + minimum_raise`; max target = `bet + stack`; only all-in may be short.
- **Short all-in does not reopen raising** for a player who already acted, unless the cumulative increase
  they face reaches a full raise (`acted_at` check). Raising then is rejected.
- Cannot bet/raise when every other live player is all-in.
- `fold`/`check`/`call` must have `amount == 0` (or omitted).

### Timeout
5 s per announced turn (unpaused time). On expiry: **check if free, else fold**.
Invalid messages do not extend the deadline.

### Disconnects are fatal (changed after the simulator's pinned commit `23ebed7`)
`remove_player` **deletes** the seat: its committed chips become anonymous dead money and its stack is gone.
`add_player` then refuses the same ID because `match_started` is true. A crash or dropped socket therefore
loses the whole match. **Implication:** the client must never crash, must keep the event loop free for
WebSocket ping/pong (heavy compute off the event loop), and must never send something that closes the socket.

### Engine differences `23ebed7 → master`
`max_players` setting; join refused after match start; disconnect = removal + dead bets; side-pot fix for
forfeited seats. Betting rules and hand evaluation are unchanged. We pin **master `0382d60`**.

## 2. Team bot v1 (`CSC4444GroupProject`)
Equity against N **random** hands (treys, 2000-3000 samples), then thresholds: open-raise if equity > 0.70,
fold if equity < pot odds − 0.05, raise if > 0.60. Known problems (measured in `poker-simulator`):
loses to tight players (nit −119 bb/100), almost never raises preflop (equity vs 5 random hands is low even
for AA), ignores fold equity, breaks the short-all-in rule, 10 s client budget vs 5 s server timeout.

## 3. Bot V2 (`poker-simulator@bot-v2-improvements`)
- Opponent stats with Beta-style priors: VPIP, PFR, pf_cont, 3-bet, postflop aggression, fold-to-bet.
- Ranges from those stats: preflop "top X%" by a 169-class strength order (blend of equity vs 1 and vs 3
  random hands), narrowed on each street the opponent bets/calls, flush/straight draws counted as strong,
  10% floor.
- EV of fold/check/call/raise sizes using `P(all fold) * pot + P(called) * (eq_called * final_pot − cost)`.
- Preflop sizing by position and limpers; all-in option when effective stack ≤ 30bb.
- Legality guard incl. the short-all-in rule. Self-reported: +185 bb/100 on the mixed table vs +112 for v1.

## 4. RangeEV (`poker-range-ev-bot`)
- **Tracker** replays the betting from consecutive snapshots (works with on-turn-only views and full broadcasts).
- **Opponent model:** Beta aggression frequencies in 4 situations; **Bayesian logistic regression** of
  P(continue | price) per situation (MAP alpha with Gaussian prior, fixed slope).
- **Ranges:** 1326 weights, Bayes update `w *= P(action | hand)` with a soft "top-f" cut + noise floor;
  passive actions cap the top of the range.
- **Weighted Monte Carlo** that keeps every simulated showdown, so one sample set evaluates every raise
  size: in each sample an opponent continues iff his range percentile ≥ 1 − c(price).
- **EV** with street-dependent realization factors; raise must beat passive options by 2% pot.
- Table-driven evaluator matched the official engine on 9,000 hands. Self-reported +119 bb/100 vs +3 for v1.

## 5. Things worth reusing
| Idea | From | Plan |
|---|---|---|
| Snapshot-diff action tracker | RangeEV | Reuse (port), extend with `last_action` events and showdown reveals |
| Bayesian continue model + Beta frequencies | RangeEV | Reuse, add hierarchical priors fit from data |
| Per-sample fold-equity EV over many sizes | RangeEV | Move to Rust, add tournament utility |
| Position-aware preflop sizing, 3-bet/VPIP stats | V2 | Reuse as features of the opponent model |
| Legality guard + short all-in rule | V2/RangeEV | Reuse; add exhaustive tests vs the official engine |
| Official-engine simulator | poker-simulator | Re-implement against `master` with timeout/illegal semantics |

## 6. Gaps nobody has addressed yet
1. **The objective.** All bots maximize chips per decision. The tournament rewards *finishing first* in a
   100-hand match: risk should depend on hands remaining and chip position.
2. **Disconnect = elimination** on the current server (see above).
3. **Showdown reveals** are visible on the live server but unused for learning.
4. **Cross-match memory** (same opponent IDs across restarted matches).
5. No measurement of tournament win rate, bust rate or latency percentiles; small samples (≤ 6 seeds).
