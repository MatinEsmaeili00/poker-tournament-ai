"""Table-adaptive risk attitude (E15): table read, results memory, persistence, review labels."""

from dataclasses import replace

from apex.adaptive import FEATURES, ResultsMemory, feature_mu, opponent_features, table_features
from apex.bot import ApexBot, Config
from apex.opponents import OpponentModel
from apex.state import read_table
from train.review import style


def payload(hand=1, profit=0, hands_played=0, ids=("me", "a", "b"), stacks=None):
    stacks = stacks or {pid: 1000 for pid in ids}
    hidden = {"rank": "?", "suit": "?", "label": "??"}
    players = []
    for pid in ids:
        players.append({"id": pid, "name": pid, "stack": stacks[pid], "bet": 0, "folded": False, "all_in": False,
                        "connected": True, "hole_cards": [hidden, hidden],
                        "profit_loss": profit if pid == "me" else 0,
                        "hands_played": hands_played})
    return {"phase": "PREFLOP", "pot": 30, "community_cards": [], "current_turn": "a", "dealer": "me",
            "small_blind_player": "a", "big_blind_player": "b", "hand_number": hand, "last_action": None,
            "small_blind": 10, "big_blind": 20, "current_bet": 20, "minimum_raise": 20, "starting_stack": 1000,
            "max_hands": 100, "hands_completed": hand - 1, "match_complete": False, "players": players}


def test_results_memory_accumulates_across_matches():
    mem = ResultsMemory()
    t = read_table(payload(hand=50, profit=300, hands_played=49))
    mem.observe(t, "me", match_id=0)
    assert mem.totals(t, "me") == (300, 49)
    t = read_table(payload(hand=100, profit=-200, hands_played=99))
    mem.observe(t, "me", match_id=0)
    t2 = read_table(payload(hand=3, profit=40, hands_played=2))
    mem.observe(t2, "me", match_id=1)                 # new match: the first one is closed
    assert mem.data == {"a,b": [-200, 99]}
    assert mem.totals(t2, "me") == (-160, 101)
    restored = ResultsMemory(mem.to_dict())
    assert restored.totals(t2, "me") == (-200, 99)    # the match in progress comes from the server


def test_results_memory_keeps_tables_apart():
    mem = ResultsMemory({"a,b": [500, 100]})
    t = read_table(payload(ids=("me", "c", "d")))
    mem.observe(t, "me", match_id=0)
    assert mem.totals(t, "me") == (0, 0)


def test_table_mu_uses_features_results_and_bounds():
    cfg = replace(Config(), tournament=True, mu_me=26.0, adaptive_mu=True,
                  mu_model={"intercept": 10.0, "coef": {"c_post": 100.0}}, mu_bounds=(10.0, 150.0))
    bot = ApexBot("me", config=cfg, seed=1)
    table = bot.observe(payload())
    feats = table_features(bot.tracker, table, "me")
    assert set(FEATURES) <= set(feats) and feats["n_opp"] == 2
    expected = 10.0 + 100.0 * feats["c_post"]
    assert abs(bot.table_mu(table) - expected) < 1e-9
    # a calling-station read pushes mu up, clipped at the bound
    for pid in ("a", "b"):
        for _ in range(300):
            bot.tracker.model(pid).record_response("post", 0.33, True)
    assert bot.table_mu(table) > expected
    big = replace(cfg, mu_model={"intercept": 1000.0, "coef": {}})
    assert ApexBot("me", config=big).table_mu(table) == 150.0
    # results: 100 pseudo-hands of the table estimate + 100 real hands at -50/hand
    res = replace(cfg, mu_model={"intercept": 60.0, "coef": {}}, results_hands=100.0)
    bot = ApexBot("me", config=res)
    table = bot.observe(payload(hand=101, profit=-5000, hands_played=100))
    assert abs(bot.table_mu(table) - 10.0) < 1e-9     # (100*60 - 5000)/200 = 5 -> clipped to 10


def test_fixed_mu_when_not_adaptive():
    bot = ApexBot("me", config=replace(Config(), tournament=True, mu_me=33.0))
    assert bot.table_mu(bot.observe(payload())) == 33.0


def test_feature_mu_is_linear():
    assert feature_mu({"c_post": 0.5, "vpip": 0.2}, {"intercept": 1.0, "coef": {"c_post": 10.0, "vpip": -5.0}}) == 5.0


def test_model_round_trip_keeps_vpip_and_hands():
    m = OpponentModel("x")
    for hit in (True, True, False):
        m.vpip.add(hit)
    m.hands = 3
    back = OpponentModel.from_dict(m.to_dict())
    assert (back.vpip.hits, back.vpip.trials, back.hands) == (2, 3, 3)
    old = {k: v for k, v in m.to_dict().items() if k not in ("vpip", "pfr", "hands")}
    assert OpponentModel.from_dict(old).vpip.trials == 0    # older files still load


def test_style_labels():
    base = {"vpip": 0.30, "pfr": 0.12, "c_post": 0.5, "c_pf": 0.4, "a_post": 0.3, "a_pf": 0.15}
    assert style({**base, "c_post": 0.9, "a_post": 0.1}) == "calling station"
    assert style({**base, "vpip": 0.12, "pfr": 0.05, "a_post": 0.1}).startswith("nit")
    assert style({**base, "vpip": 0.6, "a_pf": 0.5}) == "maniac / loose-aggressive"
    assert opponent_features(OpponentModel("y")).keys() == set(FEATURES)


def test_client_persists_results_memory(tmp_path):
    from apex.client import Client
    models = tmp_path / "opponents.json"
    client = Client("me", "ws://127.0.0.1:1", log_dir=tmp_path / "logs", models_path=models)
    client.bot.results = ResultsMemory({"a,b": [120, 80]})
    client._save_models()
    again = Client("me", "ws://127.0.0.1:1", log_dir=tmp_path / "logs", models_path=models)
    assert again.bot.results.data == {"a,b": [120, 80]}


def test_final_config_decides_with_adaptive_mu():
    from apex.final import load_final_config
    cfg = load_final_config()
    bot = ApexBot("me", config=cfg, seed=3)
    p = payload(hand=1)
    p["current_turn"] = "me"
    p["players"][0]["hole_cards"] = [{"rank": 14, "suit": "spades", "label": "AS"},
                                     {"rank": 13, "suit": "spades", "label": "KS"}]
    action, amount = bot.decide(p)
    assert bot.internal_errors == 0 and "error" not in bot.last_info
    assert action in ("fold", "call", "raise")
    if cfg.tournament and cfg.adaptive_mu:
        lo, hi = cfg.mu_bounds
        assert lo <= bot.utility.mu_me <= hi


def test_bluff_read_noise_learning_and_persistence():
    from apex.opponents import NOISE_GRID
    m = OpponentModel("x")
    start = m.noise("post_raise")
    for _ in range(12):                      # bets shown down with hands far below the cut
        m.record_noise("post_raise", 0.3, 0.0)
    assert m.noise("post_raise") > 0.5 > start
    honest = OpponentModel("y")
    for _ in range(12):
        honest.record_noise("post_raise", 0.3, 1.0)
    assert honest.noise("post_raise") <= start
    back = OpponentModel.from_dict(m.to_dict())
    assert abs(back.noise("post_raise") - m.noise("post_raise")) < 1e-9 and len(NOISE_GRID) > 5


def test_noise_map_keeps_more_of_a_frequent_bettors_range():
    import numpy as np
    from apex.tracker import keep_top
    u = np.linspace(0, 1, 1326, dtype=np.float32)
    narrow, wide = np.ones(1326, np.float32), np.ones(1326, np.float32)
    keep_top(narrow, u, 0.35, 0.10)
    keep_top(wide, u, 0.35, min(-0.1 + 3.3 * 0.35, 0.95))
    weak = u < 0.5
    assert wide[weak].sum() / wide.sum() > 3 * narrow[weak].sum() / narrow.sum()


def test_heads_up_floor():
    cfg = replace(Config(), tournament=True, mu_me=26.0, adaptive_mu=True,
                  mu_model={"intercept": -50.0, "coef": {}}, mu_bounds=(26.0, 150.0), mu_floor_hu=5.0)
    bot = ApexBot("me", config=cfg)
    assert bot.table_mu(bot.observe(payload(ids=("me", "a")))) == 5.0        # one opponent left
    assert bot.table_mu(bot.observe(payload(hand=2, ids=("me", "a", "b")))) == 26.0


def test_postmortem_reviews_an_arena_recording(tmp_path):
    import random
    from arena.match import MatchConfig, MatchRunner
    from arena.recorder import Recorder
    from arena.registry import make_bot
    from train.postmortem import review_game, split_games
    random.seed(3)
    hero = Recorder(make_bot("apex_final", "S0", seed=1), tmp_path / "g.jsonl.gz")
    runner = MatchRunner([hero, make_bot("maniac", "S1", seed=2), make_bot("calling_station", "S2", seed=3)],
                         MatchConfig(max_hands=30))
    runner.play(11)
    hero.close()
    games = list(split_games(tmp_path / "g.jsonl.gz"))
    assert len(games) == 1 and games[0][0] == "S0"
    r = review_game(*games[0])
    assert r["text"].startswith("# Game review") and "Where our chips went" in r["text"]


def test_gamebook_records_a_finished_game(tmp_path):
    from apex.gamebook import GameBook
    book = GameBook("me", tmp_path, tmp_path / "me-1.jsonl")
    book.review = lambda game: None
    bot = ApexBot("me", config=replace(Config(), tournament=True))
    bot.observe(payload())
    p = payload(hand=15, stacks={"me": 2000, "a": 1000, "b": 0})
    p.update(match_complete=True, hands_completed=15)
    rec = book.observe(p, bot)
    assert rec["won"] and rec["place"] == 1 and book.observe(p, bot) is None     # once per game
    p2 = payload(hand=1)
    p2.update(hands_completed=0)
    book.observe(p2, bot)                                                         # Restart
    p3 = payload(hand=15, stacks={"me": 0, "a": 3000, "b": 0})
    p3.update(match_complete=True, hands_completed=15)
    rec = book.observe(p3, bot)
    assert rec["busted"] and not rec["won"]
    assert len((tmp_path / "games-me.jsonl").read_text().splitlines()) == 2


def test_map_noise_forms():
    """Bluff read: the tuned line (E17) and the fitted VPIP-aware form (E17d)."""
    from apex.opponents import map_noise
    assert abs(map_noise([-0.2928, 4.2784], 0.2, 0.5) - (-0.2928 + 4.2784 * 0.2)) < 1e-9
    assert map_noise([-0.2928, 4.2784], 0.9, 0.5) == 0.95 and map_noise([0, 0], 0.5, 0.5) == 0.02
    spec = {"intercept": -3.0, "f": 4.0, "vpip": 2.0, "f_vpip": 6.0}
    tight, loose = map_noise(spec, 0.3, 0.12), map_noise(spec, 0.3, 0.6)
    assert 0.02 <= tight < loose <= 0.95        # same bet frequency: the loose player is read as the bluffer
