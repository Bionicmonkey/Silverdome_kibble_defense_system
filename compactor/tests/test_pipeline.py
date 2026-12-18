"""Pipeline tests for the atomic per-event pass (Phase 02, Plan 02-01).

Pinned contracts (the phase's whole point):
  - rename-before-delete ordering: a mid-pass stop leaves marked files plus an
    unmarked remainder, never a culled-but-unmarked file.
  - CULL-05 guards: a single-image event keeps its image; first and last are
    always kept.
  - rename-format round-trip: EVENT_FILENAME_RE.match succeeds on the composed
    name and the captured animal group equals species + parenthesized name.
  - Path.replace is used and not Path.rename.
  - non-event files in the same directory survive untouched (T-02-02).
  - cat events are recorded as errors in Plan 02-01 (naming deferred to 02-02).

Conventions mirror test_cull.py / test_settling.py: project root on sys.path,
tempfile synthetic fixtures, fixed clock, no dependency on real data.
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
from compactor.grouping import EVENT_FILENAME_RE
from compactor.pipeline import (
    apply_events,
    is_cat,
    is_uncompacted,
    marked_name,
    with_retry,
)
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
    td = tempfile.mkdtemp(prefix="compactor_pipeline_")
    yield td
    shutil.rmtree(td, ignore_errors=True)


def write_event(td, dt, animal="opossum"):
    """Write one synthetic event JPEG whose FILENAME encodes dt."""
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
    """Construct a ScannedEvent directly (unit level for the pure predicates)."""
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


class TestIsUncompacted:
    """IDEM-01: marker detection is a literal ASCII parenthesis test."""

    def test_uncompacted_label_has_no_paren(self):
        assert is_uncompacted(make_event([BASE], animal="opossum")) is True

    def test_compacted_label_with_paren_is_skipped(self):
        assert is_uncompacted(make_event([BASE], animal="opossum (No Name)")) is False

    def test_empty_label_is_uncompacted(self):
        """IDEM-01 empty: an empty label has no parenthesis -> uncompacted."""
        assert is_uncompacted(make_event([BASE], animal="")) is True


class TestIsCat:
    """IDENT-02: case-insensitive EXACT match on the normalized label (pitfall 6)."""

    @pytest.mark.parametrize("label", ["cat", "Cat", "CAT", "cAt"])
    def test_cat_variants_eligible(self, label):
        assert is_cat(make_event([BASE], animal=label)) is True

    @pytest.mark.parametrize("label", ["opossum", "dog", "category", "catdog", "cats"])
    def test_non_cat_not_eligible(self, label):
        """NOT a prefix or substring test — 'category'/'cats' are not cats."""
        assert is_cat(make_event([BASE], animal=label)) is False


class TestMarkedName:
    """IDENT-04 / C4: the datetime prefix is preserved byte-for-byte."""

    def test_composed_format(self):
        composed = marked_name("20261211_23_38_35 opossum", "opossum", "No Name")
        assert composed == "20261211_23_38_35 opossum (No Name).jpg"

    def test_round_trip_event_filename_re(self):
        """The composed name round-trips through the web app's regex."""
        species, name = "opossum", "No Name"
        composed = marked_name("20261211_23_38_35 opossum", species, name)
        m = EVENT_FILENAME_RE.match(composed)
        assert m is not None, f"composed name must match EVENT_FILENAME_RE: {composed}"
        # group(5) is the animal group: species + parenthesized name.
        assert m.group(5) == f"{species} ({name})"


class TestRenameBeforeDelete:
    """The load-bearing invariant: marking is committed before deletion."""

    def test_mid_pass_stop_leaves_marked_plus_remainder(self, events_dir, monkeypatch):
        # 48-image opossum event at 6s cadence — the curve culls 19 of them.
        for i in range(48):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="opossum")
        cfg = make_config(events_dir)
        events = scan_events(cfg, RUN_TIME)
        assert len(events) == 1

        # Simulate a mid-pass stop at the DELETE phase: Path.unlink raises.
        def _raise_stop(self, *a, **k):
            raise RuntimeError("simulated mid-pass stop at delete phase")

        monkeypatch.setattr(Path, "unlink", _raise_stop)

        report = apply_events(events, cfg, RUN_TIME)

        # The event is recorded as an error (delete failed), BUT the kept files
        # were ALREADY renamed (marked) — proving rename ran before delete.
        assert len(report.errors) == 1
        assert report.events[0].status == "error"

        names = [p.name for p in Path(events_dir).iterdir()]
        marked = [n for n in names if "(" in n]
        unmarked = [n for n in names if "(" not in n]
        assert len(marked) > 0, "rename must have run before delete"
        assert len(names) == 48, "no file may be deleted before marking"
        assert len(unmarked) > 0, "the culled remainder survives (unmarked)"


class TestCull05Guards:
    """CULL-05: never delete an event's only image or boundaries."""

    def test_single_image_event_keeps_its_image(self, events_dir):
        write_event(events_dir, BASE, animal="opossum")
        cfg = make_config(events_dir)
        events = scan_events(cfg, RUN_TIME)
        report = apply_events(events, cfg, RUN_TIME)
        assert report.events[0].status == "processed"
        names = [p.name for p in Path(events_dir).iterdir()]
        # The only image is kept (renamed to marked format), not deleted.
        assert len(names) == 1
        assert "(" in names[0]

    def test_first_and_last_always_kept(self, events_dir):
        for i in range(48):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="opossum")
        cfg = make_config(events_dir)
        events = scan_events(cfg, RUN_TIME)
        report = apply_events(events, cfg, RUN_TIME)
        assert report.events[0].status == "processed"
        names = sorted(p.name for p in Path(events_dir).iterdir())
        first_prefix = BASE.strftime("%Y%m%d_%H_%M_%S")
        last_prefix = (BASE + timedelta(seconds=6 * 47)).strftime("%Y%m%d_%H_%M_%S")
        assert any(n.startswith(first_prefix) for n in names), "first image kept"
        assert any(n.startswith(last_prefix) for n in names), "last image kept"


class TestPathReplaceNotRename:
    """Path.replace is the rename mechanism (never Path.rename)."""

    def test_rename_uses_replace_not_rename(self, events_dir, monkeypatch):
        for i in range(5):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="opossum")
        cfg = make_config(events_dir)
        events = scan_events(cfg, RUN_TIME)

        def _raise_rename(self, *a, **k):
            raise AssertionError("Path.rename must not be used — Path.replace is the contract")

        monkeypatch.setattr(Path, "rename", _raise_rename)

        report = apply_events(events, cfg, RUN_TIME)
        # If the code used Path.rename, the event would land as an error.
        assert report.events[0].status == "processed"
        assert len(report.errors) == 0
        names = [p.name for p in Path(events_dir).iterdir()]
        assert any("(" in n for n in names), "rename happened via Path.replace"


class TestNonEventFilesSurvive:
    """T-02-02: only EVENT_FILENAME_RE-matching files are deletion candidates."""

    def test_non_event_files_untouched(self, events_dir):
        for i in range(5):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="opossum")
        (Path(events_dir) / "notes.txt").write_text("not an event\n", encoding="utf-8")
        (Path(events_dir) / "20261217_10_30_00 Arm Closed.txt").write_text("", encoding="utf-8")
        cfg = make_config(events_dir)
        events = scan_events(cfg, RUN_TIME)
        report = apply_events(events, cfg, RUN_TIME)
        assert report.events[0].status == "processed"
        names = set(p.name for p in Path(events_dir).iterdir())
        assert "notes.txt" in names, "non-event file must survive"
        assert "20261217_10_30_00 Arm Closed.txt" in names, "Arm log must survive"


class TestCatIdentification:
    """Plan 02-02: cat events go through the real identification path.

    CONSCIOUS UPDATE (pitfall 7): Plan 02-01 recorded cat events as errors via
    the CatIdentificationDeferred sentinel. Plan 02-02 replaces the sentinel
    with the real call. Two failure shapes are pinned here:
      - a missing prompt file fails loudly per event (D-08) — the event is an
        error, zero mutation (per-event isolation, SAFE-02);
      - every probe failing (D-06 exhaustion) lands the event as (UnNamed)
        (D-02 fallback): still culled and renamed, the run does not abort.
    """

    def test_cat_event_named_unnamed_when_llm_unreachable(self, events_dir):
        for i in range(5):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="cat")
        cfg = make_config(events_dir)
        # Point the prompt file at a nonexistent path so load_prompt_text fails
        # loudly per event (D-08: a missing prompt must not be silent).
        cfg.prompt_file = str(Path(events_dir) / "no_such_prompt.txt")
        events = scan_events(cfg, RUN_TIME)
        report = apply_events(events, cfg, RUN_TIME)
        # The cat event is an error (prompt file missing) — per-event isolation
        # (SAFE-02) keeps the run alive; the error names the path.
        assert len(report.errors) == 1
        assert report.events[0].status == "error"
        assert "prompt file not found" in report.errors[0].lower()
        # No filesystem mutation: the cat files keep their original names.
        names = [p.name for p in Path(events_dir).iterdir()]
        assert len(names) == 5
        assert all("(" not in n for n in names)

    def test_cat_event_unnamed_when_all_probes_fail(self, events_dir, monkeypatch):
        """D-02 fallback: every probe fails -> (UnNamed), event still compacted.

        Exercises the REAL chain pipeline -> identify_event -> _probe_with_retry
        -> classify_retryable -> exhaustion -> UNNAMED by injecting a chat
        callable that always raises a retryable error (D-06).
        """
        for i in range(5):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="cat")
        cfg = make_config(events_dir)
        cfg.prompt_file = str(Path(events_dir) / "no_such_prompt.txt")
        # Bypass the prompt-file check by injecting a prompt text directly.
        monkeypatch.setattr(
            "compactor.pipeline.load_prompt_text", lambda cfg: "test prompt"
        )
        # Inject a chat callable that always raises a retryable error.
        import compactor.identify as identify_mod

        def always_fail(**kwargs):
            raise ConnectionError("simulated unreachable Ollama")

        monkeypatch.setattr(identify_mod, "_build_chat", lambda cfg: always_fail)
        events = scan_events(cfg, RUN_TIME)
        report = apply_events(events, cfg, RUN_TIME)
        assert len(report.errors) == 0
        assert report.events[0].status == "processed"
        names = [p.name for p in Path(events_dir).iterdir()]
        assert any("(UnNamed)" in n for n in names)


class TestWithRetry:
    """Bounded retry on file locks (C9 / D-03)."""

    def test_retries_then_reraises_on_oserror(self):
        calls = []

        def flaky():
            calls.append(1)
            raise OSError("locked")

        with pytest.raises(OSError):
            with_retry(flaky, attempts=3, delay_s=0)
        assert len(calls) == 3, "with_retry must attempt exactly `attempts` times"

    def test_returns_on_first_success(self):
        assert with_retry(lambda: 42, attempts=3, delay_s=0) == 42


class TestSecondRunNoOp:
    """Task 1 acceptance / IDEM-03: a second identical run changes nothing.

    Filename-as-state: after the first run every kept file carries the
    parenthetical marker, so the second run's is_uncompacted() check skips every
    event — the file set is byte-identical and no event is re-processed.
    """

    def test_second_run_is_complete_no_op(self, events_dir):
        for i in range(48):
            write_event(events_dir, BASE + timedelta(seconds=6 * i), animal="opossum")
        cfg = make_config(events_dir)

        # First run mutates: kept files renamed to the marked format, culled gone.
        events1 = scan_events(cfg, RUN_TIME)
        report1 = apply_events(events1, cfg, RUN_TIME)
        assert report1.events[0].status == "processed", "first run must mutate"
        snapshot1 = sorted(p.name for p in Path(events_dir).iterdir())
        assert len(snapshot1) < 48, "first run culled redundant images"

        # Second run: every event is now compacted (marked) -> skipped, no mutation.
        events2 = scan_events(cfg, RUN_TIME)
        report2 = apply_events(events2, cfg, RUN_TIME)
        snapshot2 = sorted(p.name for p in Path(events_dir).iterdir())

        assert snapshot1 == snapshot2, "second run must change nothing"
        assert len(report2.errors) == 0
        assert not any(r.status == "processed" for r in report2.events), (
            "second run must not re-process any event"
        )
