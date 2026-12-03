"""
What has the bot learned? A readable summary of the saved opponent models and of our own
results per table (the files the live client writes after every hand).

    python -m train.review models/opponents-group-7.json

For each opponent: hands observed, the style numbers the bot decides with (apex/adaptive.py),
the bluff read (E17: 0 = his bets mean strength, 1 = his bets say nothing about his cards; with
the number of showdowns it learned from) and a descriptive label. The label is for people; the bot itself uses the continuous numbers
(its decisions are an expected-value best response to each opponent's model, not a lookup by
label). Also prints the risk attitude the adaptive bot would use against the whole set.
"""

import argparse
import json
from pathlib import Path

from apex.adaptive import FEATURES, opponent_features
from apex.opponents import OpponentModel


def style(f):
    """Descriptive label from the style numbers (thresholds chosen for readability)."""
    if f["c_post"] >= 0.80 and f["a_post"] < 0.35:
        return "calling station"
    loose = f["vpip"] >= 0.40
    tight = f["vpip"] <= 0.22
    aggressive = f["a_pf"] >= 0.30 or f["a_post"] >= 0.50
    passive = f["pfr"] <= 0.08 and f["a_post"] < 0.25
    if tight and not aggressive:
        return "nit (tight-passive)" if passive else "nit"
    if tight:
        return "tight-aggressive"
    if loose and aggressive:
        return "maniac / loose-aggressive"
    if loose:
        return "loose-passive" if passive else "loose"
    return "aggressive" if aggressive else ("passive" if passive else "balanced")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("models", help="opponent models JSON written by the client (models/opponents-ID.json)")
    ap.add_argument("--config", help="bot config with an adaptive mu_model (default: models/final_config.json)")
    a = ap.parse_args(argv)
    data = json.loads(Path(a.models).read_text())
    models = {pid: OpponentModel.from_dict(d) for pid, d in data.items()}
    from apex.bot import ApexBot
    from apex.final import load_final_config
    from apex.gamebook import bet_noise
    cfg = load_final_config(a.config)
    bot = ApexBot("review", config=cfg)
    print(f"{'opponent':<20} {'hands':>5} " + " ".join(f"{k:>6}" for k in FEATURES)
          + f" {'bluff pf':>8} {'bluff post':>10} {'showdowns':>9}  style")
    rows = []
    for pid, m in sorted(models.items()):
        f = opponent_features(m)
        rows.append(f)
        hands = m.hands or m.vpip.trials
        shown = sum(m.noise_obs.values())
        print(f"{pid[:20]:<20} {hands:>5} " + " ".join(f"{f[k]:>6.2f}" for k in FEATURES)
              + f" {bet_noise(bot, m, 'pf'):>8.2f} {bet_noise(bot, m, 'post'):>10.2f} {shown:>9}  {style(f)}")
    results = Path(a.models).with_name(Path(a.models).stem + ".results.json")
    if results.exists():
        print("\nour results per table (finished matches):")
        for key, (profit, hands) in json.loads(results.read_text()).items():
            rate = profit / hands if hands else 0.0
            print(f"  vs {key}: {profit:+d} chips in {hands} hands ({rate:+.1f} chips/hand)")
    if rows and cfg.adaptive_mu and cfg.mu_model:
        from apex.adaptive import feature_mu
        mean = {k: sum(r[k] for r in rows) / len(rows) for k in FEATURES}
        lo, hi = cfg.mu_bounds
        mu = min(max(feature_mu(mean, cfg.mu_model), lo), hi)
        print(f"\nrisk attitude vs all of them together (mu, chips/hand of expected edge): {mu:.0f}"
              f"  (fixed default: {cfg.mu_me:.0f})")


if __name__ == "__main__":
    main()
