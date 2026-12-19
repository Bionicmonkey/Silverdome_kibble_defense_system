"""Configuration constants for MonitorApp."""

import logging
from pathlib import Path

VERSION = "0.1.0"

logger = logging.getLogger(__name__)

ANIMAL_DETECTOR_PATH = Path(r"C:\altcode\AnimalDetector")
STATE_FILE = ANIMAL_DETECTOR_PATH / "state.txt"
SNAPSHOT_FILE = ANIMAL_DETECTOR_PATH / "temp.jpg"

HOST = "0.0.0.0"
PORT = 8080

# --- Path validation ---
#
# Validity flags are computed at import, but importing this module must NOT
# print anything: the compactor imports MonitorApp.config through its grouping
# seam, and these Windows-first paths mean nothing on its host — the old
# module-level warnings fired there as alarming stderr noise on every run.
# MonitorApp's own startup warning lives in __main__.py (which checks
# DETECTOR_PATH_VALID); the getters below warn on demand when an invalid path
# is actually used.

DETECTOR_PATH_VALID = ANIMAL_DETECTOR_PATH.exists() and ANIMAL_DETECTOR_PATH.is_dir()

def get_state_file_path() -> str:
    """Return the full string path of STATE_FILE, or empty string if invalid."""
    if not DETECTOR_PATH_VALID:
        logger.warning("Detector path invalid — cannot resolve state file path")
        return ""
    return str(STATE_FILE)


def get_snapshot_file_path() -> str:
    """Return the full string path of SNAPSHOT_FILE, or empty string if invalid."""
    if not DETECTOR_PATH_VALID:
        logger.warning("Detector path invalid — cannot resolve snapshot file path")
        return ""
    return str(SNAPSHOT_FILE)


# --- Events directory config ---

# D-05 (compactor Phase 1): aligned to the test folder so the web timeline and the compactor read the same data during grouping-parity verification.
EVENTS_DIR = Path(r"C:\AnimalDetectorRoot\events")
EVENTS_DIR_VALID = EVENTS_DIR.exists() and EVENTS_DIR.is_dir()
