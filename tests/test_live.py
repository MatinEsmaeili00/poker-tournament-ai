"""End-to-end on the REAL official server (scratch copy with a short match) over WebSockets."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_live_matches_with_restart():
    config = {"turn_timeout_seconds": 5, "starting_stack": 1000, "small_blind": 10, "big_blind": 20,
              "max_hands": 15, "max_players": 6}
    out = subprocess.run([sys.executable, "-m", "live.run_live_match", "--opponents", "nit,maniac,calling_station,v2,gen_eq",
                          "--matches", "2", "--timeout", "300", "--config", json.dumps(config)],
                         cwd=ROOT, capture_output=True, text=True, timeout=420)
    assert out.returncode == 0, out.stderr[-2000:]
    report = json.loads(out.stdout[out.stdout.rindex("{\n \"matches\""):])
    assert report["matches"] == 2
    assert report["apex_rejected"] == 0
    assert report["apex_server_timeouts"] == 0
    assert report["apex_decisions"] > 0
    assert report["apex_latency_ms"]["max"] < 3000
