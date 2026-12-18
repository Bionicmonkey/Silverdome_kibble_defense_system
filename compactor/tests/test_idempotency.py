"""Idempotency locks — filename-as-state proven (IDEM-01/02/03, D-03, D-11).

The compactor keeps NO state store: an event's parenthetical marker IS its
"already compacted" flag. These tests prove the filename-as-state contract:

  - IDEM-01/03: a second run over the same dir is a complete no-op — the
    manifest of names is identical and no file is added or removed.
  - IDEM-01: an event whose label already contains a parenthesis is never
    reprocessed; an EMPTY label has no parenthesis -> treated as uncompacted.
  - IDEM-02 / D-11: the two marker strings (UnNamed) and (No Name) remain
    distinct — a fixture producing both yields two different label strings,
    never one collapsed form.
  - D-03: a partial rename leaves a partial state (no rollback); the marked
    cluster is skipped and the unmarked remainder is processed independently.

Conventions mirror test_settling.py: bootstrap header, tempfile burst, fixed
clock, write_event helper, synthetic JPEG bytes.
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

from compactor.config import CullTier, CompactorConfig
from compactor.pipeline import apply_events, is_uncompacted
from compactor.scanner import ScannedEvent, scan_events

# Fixed clocks — deterministic within the module. Events at BASE are settled at
# RUN_TIME (age 3600s >= the 3 x EVENT_GAP_SECONDS threshold).
RUN_TIME = datetime(2026, 12, 17, 12, 0, 0)
BASE = RUN_TIME - timedelta(hours=1)
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 100


@pytest.fixture(autouse=True)
def restore_events_dir():
    """scan_events/set_events_dir mutate MonitorApp.config.EVENTS_DIR — restore it."""
    from MonitorApp import config as monitor_config

    original = monitor_config.EVENTS_DIR
    yield
    monitor_config.EVENTS_DIR = original


@pytest.fixture()
def events_dir():
    td = tempfile.mkdtemp(prefix="compactor_idempotency_")
    yield td
    shutil.rmtree(td, ignore_errors=True)


def write_event(td, dt, animal="opossum"):
    """Write one synthetic event JPEG whose FILENAME encodes dt + animal."""
    name = dt.strftime("%Y%m%d_%H_%M_%S") + f" {animal}.jpg"
    (Path(td) / name).write_bytes(JPEG)


def make_config(events_dir):
    return CompactorConfig(
        events_dir=str(events_dir),
        settling_threshold_seconds=None,
        cull_curve=[CullTier(60, 1), CullTier(240, 4), CullTier(480, 6), CullTier(None, 10)],
        probe_count=3,
        ollama_endpoint="http://127.0.0.1:11434",
        ollama_model="qwencritter25",
        ollama_timeout_seconds=120,
        ollama_keep_alive="5m",
        ollama_num_ctx=None,
        # Hermetic audit log (Plan 02-03): config_path is None here, so a
        # RELATIVE audit_log would fall back to the cwd and pollute the
        # developer's durable audit log with test records. Pin it to an
        # absolute path OUTSIDE the events dir (the plan's safety prohibition).
        audit_log=str(Path(events_dir).parent / "audit.jsonl"),
    )


def make_event(members_dt, animal="opossum"):
    """Construct a ScannedEvent directly (unit level for is_uncompacted)."""
    members = [
        {
            "datetime": dt,
            "timestamp": dt.strftime("%Y%m%d_%H%M%S"),
            "name": dt.strftime("%Y%m%d_%H_%M_%S") + f" {animal}.jpg",
        }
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


def manifest(td):
    """Sorted list of file names in the events dir (the filename-as-state view)."""
    return sorted(p.name for p in Path(td).iterdir())


class TestSecondRunNoOp:
    """IDEM-01/03: a second run over the same dir is a complete no-op."""

    def test_second_run_changes_nothing(self, events_dir):
        # 48-image opossum burst at 6s cadence — the first run culls redundant
        # images and renames the kept ones to the marked format.
        for i in range(48):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="opossum")
        cfg = make_config(events_dir)

        apply_events(scan_events(cfg, RUN_TIME), cfg, RUN_TIME)
        after_first = manifest(events_dir)
        assert len(after_first) < 48, "first run must cull redundant images"

        # Second run: every event is now compacted (marked) -> skipped, no mutation.
        report2 = apply_events(scan_events(cfg, RUN_TIME), cfg, RUN_TIME)
        after_second = manifest(events_dir)

        assert after_first == after_second, "second run must change nothing"
        assert len(report2.errors) == 0
        assert not any(r.status == "processed" for r in report2.events), (
            "second run must not re-process any event"
        )

    def test_marked_event_never_reprocessed(self, events_dir):
        """An event whose label already contains a parenthesis is skipped."""
        # Pre-marked opossum files — exactly what a previous run would leave.
        for i in range(5):
            write_event(
                events_dir, BASE + timedelta(seconds=6 * i), animal="opossum (No Name)"
            )
        cfg = make_config(events_dir)
        before = manifest(events_dir)

        report = apply_events(scan_events(cfg, RUN_TIME), cfg, RUN_TIME)

        assert manifest(events_dir) == before, "a marked event must not be mutated"
        assert not any(r.status == "processed" for r in report.events)


class TestMarkerStringsDistinct:
    """IDEM-02 / D-11: (UnNamed) and (No Name) remain distinct forms."""

    def test_processed_label_has_exactly_one_marker(self, events_dir):
        for i in range(5):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="opossum")
        cfg = make_config(events_dir)
        apply_events(scan_events(cfg, RUN_TIME), cfg, RUN_TIME)
        names = manifest(events_dir)
        assert names, "the burst must have been processed"
        for n in names:
            assert n.count("(") == 1 and n.count(")") == 1, (
                f"processed label must carry exactly one parenthetical marker: {n}"
            )
            assert "(No Name)" in n, n

    def test_unnamed_and_no_name_are_distinct(self, events_dir):
        """A fixture producing both marker forms yields two distinct labels."""
        # Pre-marked cat (UnNamed) files (a Plan 02-02 artifact) — skipped.
        for i in range(3):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="cat (UnNamed)")
        # Unmarked opossum files — processed into the DISTINCT (No Name) form.
        for i in range(3):
            write_event(
                events_dir, BASE + timedelta(minutes=30, seconds=6 * i), animal="opossum"
            )
        cfg = make_config(events_dir)
        apply_events(scan_events(cfg, RUN_TIME), cfg, RUN_TIME)
        names = manifest(events_dir)
        # The pre-marked (UnNamed) cat files survive untouched (skipped)...
        assert any("(UnNamed)" in n for n in names), names
        # ...and the opossum files are processed into the distinct (No Name) form.
        assert any("(No Name)" in n for n in names), names
        # D-11: the two marker strings never collapse into one form.
        assert "(UnNamed)" != "(No Name)"


class TestPartialRenameSplit:
    """D-03: a partial rename leaves a partial state; no rollback."""

    def test_marked_cluster_skipped_unmarked_processed(self, events_dir):
        # Part of the event is already marked (a previous partial run)...
        for i in range(3):
            write_event(
                events_dir, BASE + timedelta(seconds=6 * i), animal="opossum (No Name)"
            )
        # ...part is not (a separate time block, same date).
        for i in range(3):
            write_event(
                events_dir, BASE + timedelta(minutes=10, seconds=6 * i), animal="opossum"
            )
        cfg = make_config(events_dir)

        report = apply_events(scan_events(cfg, RUN_TIME), cfg, RUN_TIME)

        statuses = {(r.animal, r.status) for r in report.events}
        # The marked cluster is skipped; the unmarked remainder is processed.
        assert ("opossum (No Name)", "skipped-in-progress") in statuses
        assert ("opossum", "processed") in statuses


class TestEmptyLabelEdge:
    """IDEM-01 empty: an empty label has no parenthesis -> uncompacted."""

    def test_empty_label_is_uncompacted(self):
        ev = make_event([BASE], animal="")
        assert is_uncompacted(ev) is True
