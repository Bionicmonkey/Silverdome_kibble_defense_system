"""Zero-modification guarantee (SAFE-01 regression lock).

A full CLI dry-run must leave the events folder byte-identical: no file
added, removed, resized, or touched — including non-event files. The CLI is
invoked as a real subprocess (`python -m compactor`) so the test exercises
the actual entry point and exit code, not an in-process shortcut.

This test is the PERMANENT regression lock for Phase 2 (which WILL add
deletion behind --apply): any future phase that adds a write path must
consciously update this test — it must not start failing silently.

PHASE 2 SPLIT (Plan 02-01 — deliberate, not silent): the two dry-run tests
in TestZeroModification below are UNCHANGED (the SAFE-01 lock is intact and
still passes). A third test, TestApplyMutation, was added for the --apply
write path that Phase 2 introduces: it mutates as projected (kept files
renamed to the marked format, non-event files survive). Dry-run remains the
DEFAULT; --apply is opt-in.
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


class TestApplyMutation:
    """Phase 2 (Plans 02-01/02-02): the --apply write path mutates as projected.

    Added deliberately when Phase 2 introduced the destructive pass — the two
    dry-run tests in TestZeroModification above are UNCHANGED (SAFE-01 lock
    intact). This burst's events all sit within the keep-all tier, so nothing
    is culled here; culling is proven in test_pipeline.py's 48-image burst.

    CONSCIOUS UPDATE (pitfall 7, Plan 02-02): the cat event is no longer a
    deferred sentinel — it goes through the real identification path. In this
    subprocess test the config's prompt_file resolves (relative to the config
    file's directory) to a MISSING file, so the cat event fails loudly per
    event (D-08) and its files are NOT mutated. The named-cat happy path is
    proven in test_apply_cli.py against a fake Ollama server.
    """

    def test_cli_apply_mutates_as_projected(self, burst_setup):
        """--apply renames kept files to the marked format and leaves the
        non-event files untouched; the cat event errors (missing prompt file,
        D-08) so its files are NOT mutated."""
        td, cfg_path = burst_setup
        before_names = set(_snapshot(td))

        env = os.environ.copy()
        # Hermetic: the subprocess must import the WORKTREE's MonitorAppweb.
        env["PYTHONPATH"] = str(_MONITORAPPWEB) + os.pathsep + env.get("PYTHONPATH", "")
        env["PYTHONIOENCODING"] = "utf-8"

        proc = subprocess.run(
            [sys.executable, "-m", "compactor", "--config", str(cfg_path), "--apply"],
            cwd=str(PROJECT_ROOT),
            env=env,
            capture_output=True,
            encoding="utf-8",
            timeout=120,
        )

        assert proc.returncode == 0, f"CLI exited {proc.returncode}; stderr: {proc.stderr}"
        assert "APPLY" in proc.stdout, proc.stdout

        after_names = set(_snapshot(td))

        # Non-event files survive untouched (T-02-02 scope discipline).
        assert "notes.txt" in after_names
        assert "20261112_10_30_00 Arm Closed.txt" in after_names

        # The opossum x3 and dog x1 events are renamed to the marked format.
        assert len([n for n in after_names if "opossum (No Name)" in n]) == 3
        assert len([n for n in after_names if "dog (No Name)" in n]) == 1
        # No original (unmarked) opossum/dog event files remain.
        assert not any(n.endswith(" opossum.jpg") for n in after_names)
        assert not any(n.endswith(" dog.jpg") for n in after_names)

        # The cat event errors (missing prompt file, D-08 — Plan 02-02 wires
        # the real identification path): its files are NOT mutated, they keep
        # their original names, and the error names the missing prompt file.
        assert len([n for n in after_names if n.endswith(" cat.jpg")]) == 2
        assert not any("cat (No Name)" in n for n in after_names)
        assert "prompt file not found" in proc.stdout.lower()