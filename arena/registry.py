"""Name -> bot factory for every strategy the arena can seat."""

_REGISTRY = {}


def register(name, factory):
    _REGISTRY[name] = factory


def _load():
    if _REGISTRY:
        return
    from .legacy_bots import LEGACY
    _REGISTRY.update(LEGACY)
    try:
        from . import extra_bots  # generated opponents + the new bot (added later)
        _REGISTRY.update(extra_bots.EXTRA)
    except ImportError as error:
        if "extra_bots" not in str(error):
            raise


def names():
    _load()
    return sorted(_REGISTRY)


def make_bot(name, player_id, seed=None):
    _load()
    if name.startswith("apex:"):
        from apex.tunable import from_name
        from .extra_bots import ApexArena
        return ApexArena(player_id, seed, config=from_name(name), strategy="apex*")
    if name not in _REGISTRY:
        raise ValueError(f"unknown bot '{name}'. Known: {', '.join(sorted(_REGISTRY))}")
    return _REGISTRY[name](player_id, seed=seed)
