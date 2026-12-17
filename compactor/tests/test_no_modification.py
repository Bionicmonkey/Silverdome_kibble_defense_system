"""Zero-modification guarantee (SAFE-01 regression lock).

A full CLI dry-run must leave the events folder byte-identical: no file
added, removed, resized, or touched — including non-event files. The CLI is
invoked as a real subprocess (`python -m compactor`) so the test exercises
the actual entry point and exit code, not an in-process shortcut.

This test is the PERMANENT regression lock for Phase 2 (which WILL add
deletion behind --apply): any future phase that adds a write path must
consciously update this test — it must not start failing silently.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

# Same bootstrap convention as test_seam.py / test_parity.py.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))


def _snapshot(directory):
    """Manifest: {name: (size, st_mtime_ns)} for every file in directory."""
    return {
        p.name: (p.stat().st_size, p.stat().st_mtime_ns)
        for p in Path(directory).iterdir()
        if p.is_file()
    }


@pytest.fixture()
def burst_setup():
    """(events_dir, config_path): synthetic burst + non-event files + temp config.

    The events dir holds the MonitorAppweb test_events.py burst (opossum x3
    within the gap, cat x2, next-day dog) PLUS non-event files ("notes.txt",
    an arm-log txt) that must ALSO survive the dry-run untouched.
    """
    td = tempfile.mkdtemp(prefix="compactor_no_mod_events_")
    cfg_dir = tempfile.mkdtemp(prefix="compactor_no_mod_cfg_")

    jpeg_data = b"\xff\xd8\xff\xe0" + b"\x00" * 100  # valid JPEG SOI + padding
    event_names = [
        "20261112_04_58_46 opossum.jpg",  # t=04:58:46
        "20261112_04_59_10 opossum.jpg",  # +24s  -> same cluster
        "20261112_04_59_40 opossum.jpg",  # +30s  -> same cluster
        "20261112_06_10_00 cat.jpg",      # animal change -> new cluster
        "20261112_06_11_15 cat.jpg",      # +75s  -> same cat cluster
        "20261113_08_00_00 dog.jpg",      # next day -> own cluster
    ]
    for n in event_names:
        (Path(td) / n).write_bytes(jpeg_data)

    # Non-event files that must also survive untouched.
    (Path(td) / "notes.txt").write_text("not an event file\n", encoding="utf-8")
    (Path(td) / "20261112_10_30_00 Arm Closed.txt").write_text("", encoding="utf-8")

    cfg = {
        "events_dir": td,
        "settling_threshold_seconds": None,
        "cull_curve": [
            {"max_distance_seconds": 60, "keep_every": 1},
            {"max_distance_seconds": 240, "keep_every": 4},
            {"max_distance_seconds": 480, "keep_every": 6},
            {"max_distance_seconds": None, "keep_every": 10},
        ],
        "probe_count": 3,
        "ollama": {
            "endpoint": "http://127.0.0.1:11434",
            "model": "qwencritter25",
            "timeout_seconds": 120,
            "keep_alive": "5m",
            "num_ctx": None,
        },
    }
    cfg_path = Path(cfg_dir) / "compactor.json"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")

    yield td, cfg_path

    shutil.rmtree(td, ignore_errors=True)
    shutil.rmtree(cfg_dir, ignore_errors=True)


class TestZeroModification:
    """SAFE-01: the Phase 1 CLI is dry-run ONLY — no write path exists."""

    def test_cli_dry_run_leaves_events_dir_byte_identical(self, burst_setup):
        """Full CLI dry-run subprocess: exit 0, manifest diff EMPTY, report
        prints DRY RUN + the Totals line."""
        td, cfg_path = burst_setup
        before = _snapshot(td)

        env = os.environ.copy()
        # Hermetic: the subprocess must import the WORKTREE's MonitorAppweb
        # (the code under development), not the editable install's copy.
        env["PYTHONPATH"] = str(_MONITORAPPWEB) + os.pathsep + env.get("PYTHONPATH", "")
        env["PYTHONIOENCODING"] = "utf-8"

        proc = subprocess.run(
            [sys.executable, "-m", "compactor", "--config", str(cfg_path)],
            cwd=str(PROJECT_ROOT),
            env=env,
            capture_output=True,
            encoding="utf-8",
            timeout=120,
        )

        assert proc.returncode == 0, f"CLI exited {proc.returncode}; stderr: {proc.stderr}"

        after = _snapshot(td)
        assert before == after, (
            "dry-run must leave the events dir byte-identical "
            f"(before={before} after={after})"
        )

        # The report states the mode and carries the SAFE-02 Totals line.
        assert "DRY RUN" in proc.stdout, proc.stdout
        assert "Totals" in proc.stdout, proc.stdout
        # The scan actually happened: the 3-cluster burst is fully processed.
        assert "Events processed: 3" in proc.stdout, proc.stdout

    def test_cli_dry_run_does_not_create_files_in_events_dir(self, burst_setup):
        """No stray artifacts (reports, locks, temp files) appear in the dir —
        the manifest key set is exactly the input file set."""
        td, cfg_path = burst_setup
        before_names = set(_snapshot(td))

        env = os.environ.copy()
        env["PYTHONPATH"] = str(_MONITORAPPWEB) + os.pathsep + env.get("PYTHONPATH", "")
        env["PYTHONIOENCODING"] = "utf-8"

        proc = subprocess.run(
            [sys.executable, "-m", "compactor", "--config", str(cfg_path)],
            cwd=str(PROJECT_ROOT),
            env=env,
            capture_output=True,
            encoding="utf-8",
            timeout=120,
        )

        assert proc.returncode == 0, f"CLI exited {proc.returncode}; stderr: {proc.stderr}"
        after_names = set(_snapshot(td))
        assert after_names == before_names, (
            f"dry-run must not add/remove files: added={after_names - before_names} "
            f"removed={before_names - after_names}"
        )