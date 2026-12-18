"""Audit-log contract tests (T-02-09, Plan 02-03).

The audit log is the durable record of every destructive operation:
  - a rename appends exactly one record with action == "rename" and a
    non-null dst;
  - a delete appends exactly one record with action == "delete" and a null
    dst;
  - the log is APPEND-ONLY: two runs produce a file whose line count is the
    SUM of the two runs' records — never a rewrite;
  - a failed audit write (open raises) logs a warning and does NOT abort the
    pipeline — the destructive operation is the point, the audit is the record;
  - the audit log path resolves relative to the CONFIG FILE's directory
    (mirroring prompt_file), never the events dir.

Conventions mirror test_pipeline.py / test_idempotency.py: bootstrap header,
tempfile fixtures, fixed clock, synthetic JPEG bytes.
"""

import json
import logging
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

from compactor import audit
from compactor.config import CullTier, CompactorConfig, ConfigError, resolve_audit_log, validate_config
from compactor.pipeline import apply_events
from compactor.scanner import scan_events

# Fixed clocks — deterministic within the module (same convention as
# test_pipeline.py / test_idempotency.py).
RUN_TIME = datetime(2026, 12, 17, 12, 0, 0)
BASE = RUN_TIME - timedelta(hours=1)
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 100

RECORD_KEYS = {"ts", "event_date", "event_label", "action", "src", "dst", "name", "outcome"}


@pytest.fixture(autouse=True)
def restore_events_dir():
    """scan_events/set_events_dir mutate MonitorApp.config.EVENTS_DIR — restore it."""
    from MonitorApp import config as monitor_config

    original = monitor_config.EVENTS_DIR
    yield
    monitor_config.EVENTS_DIR = original


@pytest.fixture(autouse=True)
def restore_audit_path():
    """audit.configure mutates module-level state — restore it after each test."""
    original = audit._log_path
    yield
    audit._log_path = original


@pytest.fixture()
def events_dir():
    td = tempfile.mkdtemp(prefix="compactor_audit_events_")
    yield td
    shutil.rmtree(td, ignore_errors=True)


@pytest.fixture()
def cfg_dir():
    td = tempfile.mkdtemp(prefix="compactor_audit_cfg_")
    yield td
    shutil.rmtree(td, ignore_errors=True)


def write_event(td, dt, animal="opossum"):
    """Write one synthetic event JPEG whose FILENAME encodes dt."""
    name = dt.strftime("%Y%m%d_%H_%M_%S") + f" {animal}.jpg"
    (Path(td) / name).write_bytes(JPEG)


def make_config(events_dir, cfg_dir):
    """A valid config whose config_path pins the audit log location:
    resolve_audit_log(cfg) == cfg_dir / "audit.jsonl"."""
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
        config_path=str(Path(cfg_dir) / "compactor.json"),
    )


def read_records(audit_path):
    """Parse the JSONL audit log into a list of dicts."""
    lines = Path(audit_path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


class TestRecordShape:
    """The record shape: a flat dict with the eight pinned keys."""

    def test_rename_appends_one_record_per_rename(self, events_dir, cfg_dir):
        """A 48-image opossum event: every kept rename appends exactly one
        record with action == "rename" and a non-null dst."""
        for i in range(48):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="opossum")
        cfg = make_config(events_dir, cfg_dir)
        audit_path = Path(cfg_dir) / "audit.jsonl"

        report = apply_events(scan_events(cfg, RUN_TIME), cfg, RUN_TIME)
        assert report.events[0].status == "processed"

        records = read_records(audit_path)
        renames = [r for r in records if r["action"] == "rename"]
        assert len(renames) == report.events[0].renamed, (
            "exactly one record per successful rename"
        )
        for r in renames:
            assert set(r.keys()) == RECORD_KEYS
            assert r["dst"] is not None, "a rename record carries the target path"
            assert r["outcome"] == "ok"
            assert r["event_label"] == "opossum"
            assert r["event_date"] == "20261217"
            assert r["name"] == "No Name"
            assert Path(r["src"]).is_absolute()
            assert Path(r["dst"]).is_absolute()

    def test_delete_appends_one_record_per_delete(self, events_dir, cfg_dir):
        """Every culled delete appends exactly one record with action ==
        "delete" and a null dst."""
        for i in range(48):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="opossum")
        cfg = make_config(events_dir, cfg_dir)
        audit_path = Path(cfg_dir) / "audit.jsonl"

        report = apply_events(scan_events(cfg, RUN_TIME), cfg, RUN_TIME)

        records = read_records(audit_path)
        deletes = [r for r in records if r["action"] == "delete"]
        assert len(deletes) == report.events[0].culled, (
            "exactly one record per successful delete"
        )
        for r in deletes:
            assert set(r.keys()) == RECORD_KEYS
            assert r["dst"] is None, "a delete record carries a null dst"
            assert r["outcome"] == "ok"
            assert Path(r["src"]).is_absolute()

    def test_record_count_equals_renamed_plus_culled(self, events_dir, cfg_dir):
        """The audit log carries exactly one record per destructive operation
        — no duplicates, no gaps."""
        for i in range(48):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="opossum")
        cfg = make_config(events_dir, cfg_dir)
        audit_path = Path(cfg_dir) / "audit.jsonl"

        report = apply_events(scan_events(cfg, RUN_TIME), cfg, RUN_TIME)

        records = read_records(audit_path)
        assert len(records) == report.events[0].renamed + report.events[0].culled


class TestAppendOnly:
    """The audit log is append-only: two runs produce the SUM of records."""

    def test_two_runs_produce_the_sum_of_records(self, events_dir, cfg_dir):
        """Two independent mutating runs append to the SAME log: the line count
        is the sum, never a rewrite."""
        audit_path = Path(cfg_dir) / "audit.jsonl"

        # Run 1: a 48-image opossum event.
        for i in range(48):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="opossum")
        cfg = make_config(events_dir, cfg_dir)
        report1 = apply_events(scan_events(cfg, RUN_TIME), cfg, RUN_TIME)
        count1 = len(read_records(audit_path))
        assert count1 == report1.events[0].renamed + report1.events[0].culled

        # Run 2: a DIFFERENT event dir, same audit log — the log grows.
        events_dir2 = tempfile.mkdtemp(prefix="compactor_audit_events2_")
        try:
            for i in range(5):
                write_event(events_dir2, BASE + timedelta(minutes=30, seconds=6 * i), animal="opossum")
            cfg2 = make_config(events_dir2, cfg_dir)
            report2 = apply_events(scan_events(cfg2, RUN_TIME), cfg2, RUN_TIME)
            count2 = len(read_records(audit_path))
        finally:
            shutil.rmtree(events_dir2, ignore_errors=True)

        assert count2 == count1 + report2.events[0].renamed + report2.events[0].culled, (
            "the audit log is append-only: line count is the SUM, not a rewrite"
        )

    def test_second_run_over_same_dir_adds_no_records(self, events_dir, cfg_dir):
        """IDEM-03 interplay: the second run is a no-op, so it appends NOTHING
        — the log keeps exactly the first run's records."""
        for i in range(48):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="opossum")
        cfg = make_config(events_dir, cfg_dir)
        audit_path = Path(cfg_dir) / "audit.jsonl"

        apply_events(scan_events(cfg, RUN_TIME), cfg, RUN_TIME)
        count1 = len(read_records(audit_path))

        apply_events(scan_events(cfg, RUN_TIME), cfg, RUN_TIME)
        count2 = len(read_records(audit_path))

        assert count2 == count1, "a no-op run appends no audit records"


class TestNonBlockingFailure:
    """A failed audit write logs a warning and does NOT abort the pipeline."""

    def test_failed_audit_write_does_not_abort_the_run(self, events_dir, cfg_dir, monkeypatch, caplog):
        """Monkeypatch open to raise: every audit write fails, the pipeline
        still completes the destructive operations, and a warning is logged."""
        for i in range(48):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="opossum")
        cfg = make_config(events_dir, cfg_dir)
        audit_path = Path(cfg_dir) / "audit.jsonl"

        def _raise_oserror(*args, **kwargs):
            raise OSError("simulated unwritable audit log")

        monkeypatch.setattr("builtins.open", _raise_oserror)

        with caplog.at_level(logging.WARNING, logger="compactor.audit"):
            report = apply_events(scan_events(cfg, RUN_TIME), cfg, RUN_TIME)

        # The pipeline completed: the event was processed, files were mutated.
        assert report.events[0].status == "processed"
        assert len(report.errors) == 0
        names = [p.name for p in Path(events_dir).iterdir()]
        assert any("(" in n for n in names), "renames still happened"
        assert len(names) < 48, "deletes still happened"

        # The audit write failed loudly (warning) but never aborted the run.
        audit_warnings = [r for r in caplog.records if "audit write failed" in r.getMessage()]
        assert len(audit_warnings) == report.events[0].renamed + report.events[0].culled
        # The audit log was never created (every write failed).
        assert not audit_path.exists()

    def test_record_is_a_noop_when_unconfigured(self):
        """The module starts disabled (no path configured): record() is a
        silent no-op that never raises — the pipeline contract is that the
        audit can never be the reason a run aborts."""
        audit.configure(None)
        audit.record({"action": "rename", "src": "x", "dst": "y"})  # must not raise


class TestAuditLogPathResolution:
    """The audit log path resolves relative to the CONFIG FILE's directory
    (mirroring prompt_file), never the events dir."""

    def test_relative_audit_log_resolves_against_config_file_dir(self, cfg_dir):
        cfg = make_config(str(cfg_dir), cfg_dir)
        assert resolve_audit_log(cfg) == Path(cfg_dir) / "audit.jsonl"

    def test_absolute_audit_log_is_used_as_is(self, cfg_dir, tmp_path):
        cfg = make_config(str(cfg_dir), cfg_dir)
        cfg.audit_log = str(tmp_path / "absolute_audit.jsonl")
        assert resolve_audit_log(cfg) == tmp_path / "absolute_audit.jsonl"

    def test_audit_log_falls_back_to_cwd_without_config_path(self, cfg_dir):
        cfg = make_config(str(cfg_dir), cfg_dir)
        cfg.config_path = None
        assert resolve_audit_log(cfg) == Path.cwd() / "audit.jsonl"

    def test_audit_log_never_lands_in_the_events_dir(self, events_dir, cfg_dir):
        """The plan's safety prohibition: the audit log lives OUTSIDE the
        events dir — a relative audit_log resolves against the config file's
        directory, not the scanned folder."""
        cfg = make_config(events_dir, cfg_dir)
        resolved = resolve_audit_log(cfg)
        assert Path(cfg.events_dir) not in resolved.parents

    def test_empty_audit_log_fails_validation(self, cfg_dir):
        cfg = make_config(str(cfg_dir), cfg_dir)
        cfg.audit_log = ""
        with pytest.raises(ConfigError, match="audit_log"):
            validate_config(cfg)

    def test_load_config_applies_audit_log_default(self, cfg_dir):
        """A config file WITHOUT an audit_log key still gets the default."""
        cfg_path = Path(cfg_dir) / "compactor.json"
        cfg_path.write_text(
            json.dumps(
                {
                    "events_dir": str(cfg_dir),
                    "cull_curve": [{"max_distance_seconds": 60, "keep_every": 1},
                                   {"max_distance_seconds": None, "keep_every": 10}],
                    "probe_count": 3,
                    "ollama": {"endpoint": "http://127.0.0.1:11434"},
                }
            ),
            encoding="utf-8",
        )
        from compactor.config import load_config

        cfg = load_config(cfg_path)
        assert cfg.audit_log == "audit.jsonl"
        assert resolve_audit_log(cfg) == Path(cfg_dir) / "audit.jsonl"
