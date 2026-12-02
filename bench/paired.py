"""
Paired comparison of hero runs made with the same --seed and pool (common random numbers:
identical lineups, seats and decks per match index). Reports the per-match difference in
win share, final chips and bust with a 95% CI, which is far tighter than comparing two
independent win rates.

    python -m bench.paired results/e3/apex.matches.json results/e4/apex_sized.matches.json
"""

import json
import math
import sys


def hero_rows(path):
    rows = {}
    for m in json.load(open(path)):
        seat = m.get("hero_seat")
        if seat is None:
            continue
        s = m["seats"][seat]
        rows[m["seed"]] = (s["win_share"], s["final_stack"], 1.0 if s["busted"] else 0.0)
    return rows


def compare(a_path, b_path):
    a, b = hero_rows(a_path), hero_rows(b_path)
    common = sorted(set(a) & set(b))
    out = {"n": len(common)}
    for k, name in enumerate(("win", "chips", "bust")):
        d = [b[s][k] - a[s][k] for s in common]
        mean = sum(d) / len(d)
        sd = math.sqrt(sum((x - mean) ** 2 for x in d) / max(len(d) - 1, 1))
        out[name] = (mean, 1.96 * sd / math.sqrt(len(d)))
        out[name + "_a"] = sum(a[s][k] for s in common) / len(common)
        out[name + "_b"] = sum(b[s][k] for s in common) / len(common)
    return out


def main():
    base = sys.argv[1]
    for other in sys.argv[2:]:
        r = compare(base, other)
        print(f"{other} vs {base} (n={r['n']}): win {100 * r['win_a']:.1f}% -> {100 * r['win_b']:.1f}% "
              f"(diff {100 * r['win'][0]:+.1f} ± {100 * r['win'][1]:.1f} pp), chips {r['chips'][0]:+.0f} ± {r['chips'][1]:.0f}, "
              f"bust {100 * r['bust'][0]:+.1f} ± {100 * r['bust'][1]:.1f} pp")


if __name__ == "__main__":
    main()
