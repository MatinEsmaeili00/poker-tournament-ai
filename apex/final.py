"""
The tournament configuration as data: models/final_config.json is loaded both by the arena
(bot name "apex_final", used for validation) and by the live client (python -m apex), so the
bot that plays the tournament is exactly the bot that was validated.

Format: {"config": {Config fields}, "params": {decision Params fields}, "source": "..."}
"""

import json
from dataclasses import fields, replace
from pathlib import Path

from .bot import Config
from .decision import Params

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = ROOT / "models" / "final_config.json"


def load_final_config(path=None):
    path = Path(path) if path else DEFAULT_PATH
    if not path.is_absolute() and not path.exists():
        path = ROOT / path
    cfg = Config()
    if not path.exists():
        if path != DEFAULT_PATH:          # a named config that is missing is an error, not the defaults
            raise FileNotFoundError(path)
        return cfg
    data = json.loads(path.read_text())
    known = {f.name for f in fields(Config)}
    overrides = {k: v for k, v in data.get("config", {}).items() if k in known and k not in ("params", "priors")}
    p = data.get("params", {})
    if p:
        pk = {f.name for f in fields(Params)}
        p = {k: (tuple(v) if isinstance(v, list) else v) for k, v in p.items() if k in pk}
        overrides["params"] = replace(cfg.params, **p)
    return replace(cfg, **overrides)
