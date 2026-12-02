"""Record every state message a bot receives, in the live client's JSONL format (gzip)."""

import gzip
import json

from .botapi import ArenaBot


class Recorder(ArenaBot):
    def __init__(self, inner, path):
        super().__init__(inner.player_id, inner.seed)
        self.inner = inner
        self.strategy = inner.strategy
        self.wants_broadcasts = True
        self.file = gzip.open(path, "at", compresslevel=5)
        self.file.write(json.dumps({"type": "meta", "player_id": inner.player_id}) + "\n")

    def _write(self, payload):
        self.file.write(json.dumps({"type": "state", "payload": payload}, separators=(",", ":")) + "\n")

    def observe(self, payload):
        self._write(payload)
        if self.inner.wants_broadcasts:
            self.inner.observe(payload)

    def decide(self, payload):
        return self.inner.decide(payload)

    @property
    def internal_errors(self):
        return getattr(self.inner, "internal_errors", 0)

    def close(self):
        self.file.close()
        self.inner.close()
