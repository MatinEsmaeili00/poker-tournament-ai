"""Paired differences between heroes in a bench.validate run (identical matches per field)."""

import sys
from pathlib import Path

from bench.paired import compare


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "results/validation")
    hero = sys.argv[2] if len(sys.argv) > 2 else "apex_final"
    print(f"| field | {hero} vs | win rate | paired diff (pp) | bust diff (pp) | chips diff |")
    print("|---|---|---|---|---|---|")
    for path in sorted(out.glob(f"*__{hero}.matches.json")):
        field = path.name.split("__")[0]
        for other in sorted(out.glob(f"{field}__*.matches.json")):
            name = other.name.split("__")[1].replace(".matches.json", "")
            if name == hero:
                continue
            r = compare(other, path)
            print(f"| {field} | {name} | {100 * r['win_b']:.1f}% vs {100 * r['win_a']:.1f}% | "
                  f"**{100 * r['win'][0]:+.1f} ± {100 * r['win'][1]:.1f}** | {100 * r['bust'][0]:+.1f} ± {100 * r['bust'][1]:.1f} | "
                  f"{r['chips'][0]:+.0f} ± {r['chips'][1]:.0f} |")


if __name__ == "__main__":
    main()
