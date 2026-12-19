"""A tiny hash-chained memory store — the demo stand-in for NouGen shards.

Each record is one JSON line. A record's hash covers its own contents plus
the previous record's hash, so editing any line breaks every hash after it.
That's the same tamper-evidence idea production shards use, minus everything
else production shards do (see README).

Stdlib only. No network, no API keys, no spend.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


class ShardMemory:
    """Append-only JSONL store with a SHA-256 hash chain."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.touch()

    # -- reading ---------------------------------------------------------
    def records(self) -> list[dict]:
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                out.append(json.loads(line))
        return out

    def __len__(self) -> int:
        return len(self.records())

    def verify(self) -> tuple[bool, str]:
        """Recompute the whole chain. Returns (ok, human-readable verdict)."""
        prev = GENESIS
        records = self.records()
        for i, rec in enumerate(records):
            if rec.get("prev") != prev:
                return False, f"record {i} ({rec.get('id')}) points at the wrong parent"
            body = {k: v for k, v in rec.items() if k != "hash"}
            expected = hashlib.sha256(_canonical(body)).hexdigest()
            if expected != rec.get("hash"):
                return False, f"record {i} ({rec.get('id')}) was edited after it was written"
            prev = rec["hash"]
        return True, f"chain intact, {len(records)} records"

    # -- writing ---------------------------------------------------------
    def remember(self, kind: str, project: str, text: str, *, when: str | None = None) -> dict:
        """Append one memory. Kinds: project, decision, taste, fix, vocabulary,
        reference, guardrail. `when` is injectable so tests and demo runs can
        pin timestamps and stay deterministic."""
        records = self.records()
        rec = {
            "id": f"shard-{len(records) + 1:04d}",
            "prev": records[-1]["hash"] if records else GENESIS,
            "when": when or datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "kind": kind,
            "project": project,
            "text": text,
        }
        rec["hash"] = hashlib.sha256(_canonical(rec)).hexdigest()
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
        return rec

    def remember_if_new(self, kind: str, project: str, text: str, *, when: str | None = None):
        """Same as remember(), but an identical (kind, project, text) isn't
        written twice. Returns the record, or None if it was already known."""
        for rec in self.records():
            if (rec["kind"], rec["project"], rec["text"]) == (kind, project, text):
                return None
        return self.remember(kind, project, text, when=when)

    # -- recall ----------------------------------------------------------
    def recall(self, project: str | None = None, keywords: tuple[str, ...] = ()) -> list[dict]:
        """Everything known about a project, plus any record whose text hits
        one of the keywords. Keyword matching is honest about being keyword
        matching — production shards also search by meaning."""
        hits, seen = [], set()
        lowered = tuple(k.lower() for k in keywords if k)
        for rec in self.records():
            same_project = project is not None and rec["project"] == project
            keyword_hit = any(k in rec["text"].lower() for k in lowered)
            if (same_project or keyword_hit) and rec["id"] not in seen:
                seen.add(rec["id"])
                hits.append(rec)
        return hits

    def projects(self) -> list[str]:
        seen = []
        for rec in self.records():
            if rec["project"] not in seen:
                seen.append(rec["project"])
        return seen
