"""
E14 summary: win rate of the final bot with each fixed risk attitude (utility drift mu) against
5 copies of each opponent type, the best mu per type, and the bot's realized chips/hand.

    python -m bench.oracle_mu results/e14
"""

import json
import re
import sys
from pathlib import Path

BASE_MU = 26.53


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "results/e14")
    table = {}
    for path in folder.glob("*.json"):
        if path.name.endswith(".matches.json"):
            continue
        hero, opp = path.stem.split("__")
        m = re.search(r"mu_me_([0-9.]+)", hero)
        mu = float(m.group(1)) if m else BASE_MU
        rows = json.loads(path.read_text())["summary"]
        r = next(x for x in rows if x["strategy"].endswith("(hero)"))
        table.setdefault(opp, {})[mu] = r
    mus = sorted({mu for v in table.values() for mu in v})
    print("| opponents (x5) | " + " | ".join(f"mu {mu:g}" for mu in mus) +
          " | best mu | gain vs final | chips/hand at mu 26.5 |")
    print("|---|" + "---|" * (len(mus) + 3))
    gains = []
    for opp in sorted(table):
        row = table[opp]
        best = max(row, key=lambda mu: row[mu]["win_rate"])
        base = row.get(BASE_MU)
        gain = row[best]["win_rate"] - base["win_rate"] if base else float("nan")
        gains.append(gain)
        drift = base["bb_per_100"] * 20 / 100 if base else float("nan")
        cells = [f"{100 * row[mu]['win_rate']:.1f}" if mu in row else "" for mu in mus]
        print(f"| {opp} | " + " | ".join(cells) + f" | {best:g} | {100 * gain:+.1f} | {drift:+.0f} |")
    print(f"\nmean oracle gain over the fixed mu: {100 * sum(gains) / len(gains):+.1f} pp")


if __name__ == "__main__":
    main()
