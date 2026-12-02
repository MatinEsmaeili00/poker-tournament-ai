"""
Fetch the OFFICIAL competition server, unchanged, at a pinned commit.

The official repo (binaya07/ai-poker-server) has no license file, so its code is not
stored in this repository. This script clones it into ./official/ai-poker-server (git
ignored), checks out the pinned commit, and verifies the SHA-256 of the engine and server.

    python scripts/get_engine.py                 # pinned commit (default)
    python scripts/get_engine.py --ref master    # newest server (prints the new hashes)

Nothing in the official code is modified: the arena imports `app.engine.PokerEngine`
and subclasses it only to give the deck its own seeded random generator.
"""

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

REPO_URL = "https://github.com/binaya07/ai-poker-server.git"
PINNED_COMMIT = "0382d601433e2ea20939ee89358300232734aca7"
EXPECTED_SHA256 = {
    "app/engine.py": "f1b1937f94d870e5afab27d29444d4aecb296b795955f08edcc4cec163c56e59",
    "app/server.py": "f0f43c4d0aa2e2ec82730113a2e0ceb746927b13d984e70c82ec825aaff968e9",
}
ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "official" / "ai-poker-server"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--ref", default=PINNED_COMMIT, help="commit/branch to check out")
    parser.add_argument("--source", default=REPO_URL, help="git URL or local clone path")
    args = parser.parse_args(argv)

    if not (TARGET / ".git").exists():
        TARGET.parent.mkdir(parents=True, exist_ok=True)
        run("git", "clone", "--quiet", args.source, str(TARGET))
    else:
        run("git", "fetch", "--quiet", "--all", cwd=TARGET)
    ref = args.ref if args.ref == PINNED_COMMIT else f"origin/{args.ref}" if "/" not in args.ref and len(args.ref) < 40 else args.ref
    try:
        run("git", "checkout", "--quiet", "--detach", ref, cwd=TARGET)
    except subprocess.CalledProcessError:
        run("git", "checkout", "--quiet", "--detach", args.ref, cwd=TARGET)

    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=TARGET, capture_output=True, text=True).stdout.strip()
    print(f"official server at {TARGET} (commit {head})")
    ok = True
    for rel, expected in EXPECTED_SHA256.items():
        actual = sha256(TARGET / rel)
        match = actual == expected
        ok &= match
        print(f"  {rel}: {actual} {'OK' if match else 'DIFFERS from pinned hash'}")
    if not ok:
        if head == PINNED_COMMIT:
            print("ERROR: pinned commit has unexpected contents", file=sys.stderr)
            return 1
        print("NOTE: not the pinned commit. Re-run the arena tests before trusting results.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
