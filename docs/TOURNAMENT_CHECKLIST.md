# Tournament-day checklist

## The day before
1. `git pull`, rebuild the core: `.venv/bin/maturin develop --release -m core/Cargo.toml`
2. Fetch the server code the tournament will actually run and re-test against it:
   `python scripts/get_engine.py --ref master` (prints whether the engine/server changed), then
   `.venv/bin/python -m pytest` — includes a real-server end-to-end test (`tests/test_live.py`).
3. If the organizers publish different settings (blinds, stacks, hands, timeout), rehearse with them:
   `python -m live.run_live_match --config '{"turn_timeout_seconds":5,"starting_stack":1000,"small_blind":10,"big_blind":20,"max_hands":100,"max_players":6}'`
   The bot reads blinds, stacks and `max_hands` from every state message, so nothing needs changing.
4. Optional: if you have logs of earlier matches against the same opponents, pre-load their models:
   `python -m train.replay logs/*.jsonl --out models/opponents-YOUR-ID.json`

## At the event
1. Start inside tmux/screen: `scripts/run_forever.sh YOUR-ID ws://SERVER_HOST:8000/ws "Team Name"`
   (use `wss://` if the server is behind HTTPS).
2. Check the log shows `joined as YOUR-ID`, then wait for the instructor to press Start.
3. **Never start a second copy with the same ID**: the server hands the seat to the newest socket.
4. **Do not stop the bot during a match**: a disconnect deletes the seat and its chips; the server
   refuses rejoining until the next lobby. Between matches (after Restart) rejoining is fine.
5. Keep the machine awake and on a wired network if possible. The bot answers in ~1–15 ms and
   sends a safe action after 3 s at the latest (`--budget`), leaving 2 s for network delay.

## After each match
- `logs/YOUR-ID-*.jsonl` contains every message; opponent models are saved automatically to
  `models/opponents-YOUR-ID.json` after every hand and reloaded on restart (our own results per
  table go to `models/opponents-YOUR-ID.results.json`).
- Every finished game is recorded automatically: one line in `logs/games-YOUR-ID.jsonl` (players,
  final chips, place, won or lost, the bot's read of each opponent) and a review in
  `logs/reviews/YOUR-ID-<time>-gameN.md` (where the chips went, our folds to each opponent's bets, the
  bluffs each opponent showed, the biggest losing hands). The log line `game N finished: ...` says so.
- See what the bot learned about each opponent (style, bluff read) and which risk attitude it will use:
  `python -m train.review models/opponents-YOUR-ID.json`
- These files describe other teams' bots: keep them private (they are git-ignored).
