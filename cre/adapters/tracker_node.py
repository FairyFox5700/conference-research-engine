from __future__ import annotations

import json
import subprocess
from pathlib import Path

from cre.domain.models import TrackerBackup

_NODE_SCRIPT = """
const core = require(process.argv[1]);
process.stdout.write(JSON.stringify({
  version: 5,
  opportunities: core.SEED_OPPORTUNITIES,
  talks: core.SEED_TALKS,
  dismissedIds: []
}));
""".strip()


def load_tracker_catalog(tracker_directory: Path) -> TrackerBackup:
    """Load the tracker's merged seed catalog without changing its files or state."""
    core_path = tracker_directory.resolve() / "tracker-core.js"
    if not core_path.is_file():
        raise FileNotFoundError(f"tracker core not found: {core_path}")
    completed = subprocess.run(
        ["node", "-e", _NODE_SCRIPT, str(core_path)],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return TrackerBackup.model_validate(json.loads(completed.stdout))
