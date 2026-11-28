from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from cre.domain.models import SnapshotRecord, TrackerBackup, canonical_payload


@dataclass
class SnapshotStore:
    records: dict[str, SnapshotRecord] = field(default_factory=dict)

    def put(self, backup: TrackerBackup) -> tuple[SnapshotRecord, bool]:
        canonical = json.dumps(
            canonical_payload(backup), ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        digest = hashlib.sha256(canonical).hexdigest()
        snapshot_id = f"snap_{digest[:12]}"
        existing = self.records.get(snapshot_id)
        if existing is not None:
            return existing, False
        record = SnapshotRecord(snapshot_id=snapshot_id, content_sha256=digest, payload=backup)
        self.records[snapshot_id] = record
        return record, True

    def get(self, snapshot_id: str) -> SnapshotRecord | None:
        return self.records.get(snapshot_id)
