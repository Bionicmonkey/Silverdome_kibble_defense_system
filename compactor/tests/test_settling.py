"""Settling filter tests (SAFE-04, D-06/D-07).

D-06: an event is "in progress" when its NEWEST image is younger than the
settling threshold — measured from the filename-derived datetime (the same
clock MonitorAppweb's grouper uses), not file mtime.

D-07: the default threshold is 3 x EVENT_GAP_SECONDS (the IMPORTED web-app
constant), never a literal — changing the gap to 200 makes the threshold 600
with zero compactor code edits.

Semantics pinned here:
  - age >  threshold -> settled     -> in_progress=False (processed)
  - age == threshold -> settled     -> in_progress=False (skip only when STRICTLY younger)
  - age <  threshold -> in-progress -> in_progress=True  (skipped, still returned)
  - explicit settling_threshold_seconds = 0 -> nothing skipped

Member datetimes come from FILENAMES, so every age computation below is exact
and deterministic — no wall-clock races.
"""

import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))

from compactor import scanner
from compactor.config import CullTier, CompactorConfig, effective_settling_threshold
from compactor.grouping import EVENT_GAP_SECONDS
from compactor.scanner import ScannedEvent, scan_events

# Fixed run clock — deterministic within the module.
RUN_TIME = datetime(2026, 12, 17, 12, 0, 0)


@pytest.fixture(autouse=True)
def restore_events_dir():
    """scan_events/set_events_dir mutate MonitorApp.config.EVENTS_DIR — restore it."""
    from MonitorApp import config as monitor_config

    original = monitor_config.EVENTS_DIR
    yield
    monitor_config.EVENTS_DIR = original


@pytest.fixture()
def events_dir():
    td = tempfile.mkdtemp(prefix="compactor_settling_")
    yield td
    shutil.rmtree(td, ignore_errors=True)


def make_config(events_dir, settling_threshold_seconds=None):
    return CompactorConfig(
        events_dir=str(events_dir),
        settling_threshold_seconds=settling_threshold_seconds,
        cull_curve=[CullTier(60, 1), CullTier(None, 10)],
        probe_count=3,
        ollama_endpoint="http://127.0.0.1:11434",
        ollama_model="qwencritter25",
        ollama_timeout_seconds=120,
        ollama_keep_alive="5m",
        ollama_num_ctx=None,
    )


def write_event(td, dt, animal="cat"):
    """Write one synthetic event JPEG whose FILENAME encodes dt."""
    name = dt.strftime("%Y%m%d_%H_%M_%S") + f" {animal}.jpg"
    (Path(td) / name).write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 100)


def make_event(members_dt, animal="cat"):
    """Construct a ScannedEvent directly (unit level for is_settled)."""
    members = [
        {"datetime": dt, "timestamp": dt.strftime("%Y%m%d_%H%M%S")}
        for dt in members_dt
    ]
    stamps = [m["timestamp"] for m in members]
    return ScannedEvent(
        date_str=stamps[0][:8],
        animal=animal,
        members=members,
        start_ts=stamps[0],
        end_ts=stamps[-1],
        event_count=len(members),
    )


class TestIsSettledUnit:
    """is_settled(event, run_time, threshold_seconds) — SAFE-04 semantics."""

    def test_scanner_exposes_is_settled(self):
        assert hasattr(scanner, "is_settled"), (
            "SAFE-04: scanner.is_settled() must exist (Plan 01-02 Task 1)"
        )

    def test_age_exactly_threshold_is_settled(self):
        """Boundary: age == threshold -> settled (skip only when STRICTLY younger)."""
        ev = make_event([RUN_TIME - timedelta(seconds=360)])
        assert scanner.is_settled(ev, RUN_TIME, 360) is True

    def test_age_below_threshold_is_in_progress(self):
        ev = make_event([RUN_TIME - timedelta(seconds=60)])
        assert scanner.is_settled(ev, RUN_TIME, 360) is False

    def test_age_above_threshold_is_settled(self):
        ev = make_event([RUN_TIME - timedelta(seconds=3600)])
        assert scanner.is_settled(ev, RUN_TIME, 360) is True

    def test_uses_newest_member_datetime(self):
        """D-06: the age is measured from the NEWEST image, not the oldest."""
        ev = make_event([
            RUN_TIME - timedelta(seconds=3600),  # oldest
            RUN_TIME - timedelta(seconds=60),    # newest -> drives the verdict
        ])
        assert scanner.is_settled(ev, RUN_TIME, 360) is False


class TestScanEventsSettling:
    """scan_events(cfg, run_time) flags in_progress; skipped events are STILL returned."""

    def test_in_progress_event_flagged(self, events_dir):
        write_event(events_dir, RUN_TIME - timedelta(seconds=60), animal="cat")
        scanned = scan_events(make_config(events_dir), RUN_TIME)
        assert len(scanned) == 1
        assert scanned[0].in_progress is True

    def test_settled_event_processed(self, events_dir):
        write_event(events_dir, RUN_TIME - timedelta(seconds=3600), animal="dog")
        scanned = scan_events(make_config(events_dir), RUN_TIME)
        assert len(scanned) == 1
        assert scanned[0].in_progress is False

    def test_boundary_age_equals_threshold_processed(self, events_dir):
        """Default threshold = 3 x EVENT_GAP_SECONDS; age == threshold -> processed."""
        threshold = 3 * EVENT_GAP_SECONDS
        write_event(events_dir, RUN_TIME - timedelta(seconds=threshold), animal="bird")
        scanned = scan_events(make_config(events_dir), RUN_TIME)
        assert scanned[0].in_progress is False

    def test_skipped_events_still_returned(self, events_dir):
        """SAFE-04 visibility: in-progress events are returned, not dropped."""
        write_event(events_dir, RUN_TIME - timedelta(seconds=60), animal="cat")
        write_event(events_dir, RUN_TIME - timedelta(seconds=3600), animal="dog")
        scanned = scan_events(make_config(events_dir), RUN_TIME)
        assert len(scanned) == 2, "skipped events must STILL be returned (SAFE-04)"
        flags = {ev.animal: ev.in_progress for ev in scanned}
        assert flags == {"cat": True, "dog": False}

    def test_explicit_zero_threshold_disables_skipping(self, events_dir):
        write_event(events_dir, RUN_TIME, animal="cat")  # age 0
        write_event(events_dir, RUN_TIME - timedelta(seconds=1), animal="dog")
        scanned = scan_events(
            make_config(events_dir, settling_threshold_seconds=0), RUN_TIME
        )
        assert all(ev.in_progress is False for ev in scanned)

    def test_explicit_threshold_override(self, events_dir):
        write_event(events_dir, RUN_TIME - timedelta(seconds=60), animal="cat")
        write_event(events_dir, RUN_TIME - timedelta(seconds=10), animal="dog")
        scanned = scan_events(
            make_config(events_dir, settling_threshold_seconds=30), RUN_TIME
        )
        flags = {ev.animal: ev.in_progress for ev in scanned}
        assert flags == {"cat": False, "dog": True}


class TestDefaultThresholdDerivation:
    """D-07: default threshold == 3 x the IMPORTED EVENT_GAP_SECONDS.

    NOTE: the monkeypatch targets compactor.config.EVENT_GAP_SECONDS — the
    binding effective_settling_threshold() actually reads. Python binds
    `from compactor.grouping import EVENT_GAP_SECONDS` at import time, so
    patching MonitorApp.grouping's name would NOT propagate; patching the
    consumer module's binding proves the derivation is 3 x the imported
    constant (never a literal), which is the D-07 guarantee.
    """

    def test_default_threshold_tracks_imported_gap(self, monkeypatch):
        import compactor.config as cfg_mod
        from MonitorApp.grouping import EVENT_GAP_SECONDS as monitor_gap

        # The compactor's binding IS the web app's constant (import chain intact).
        assert cfg_mod.EVENT_GAP_SECONDS == monitor_gap

        monkeypatch.setattr(cfg_mod, "EVENT_GAP_SECONDS", 200)
        cfg = make_config(str(PROJECT_ROOT), settling_threshold_seconds=None)
        assert effective_settling_threshold(cfg) == 600

    def test_explicit_settling_wins_over_derivation(self):
        cfg = make_config(str(PROJECT_ROOT), settling_threshold_seconds=42)
        assert effective_settling_threshold(cfg) == 42
