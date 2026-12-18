"""Real-data regression lock (Phase 02, Plan 02-03, Task 3).

Pins the real-data invariants against a SYNTHETIC fixture that mimics the
real-data distribution — never the live events dir (the live dir is
destructive and MUST NOT be touched by the test suite; the threat model's
"test suite -> live events dir" boundary is enforced by construction: every
fixture here is a tempfile.mkdtemp directory).

The fixture mirrors the researcher's snapshot of C:/AnimalDetectorRoot/events
(6,183 images; 92 clusters; median 46 images/event; max 265; ~6s cadence):
  - three median opossum events (46 images, 6s cadence),
  - one large opossum event (265 images) at a 15s cadence,
  - one small opossum event (3 images),
  - one cat event (46 images, 6s cadence) exercising the (UnNamed) path.

Why the 15s cadence on the large event: at the real-data ~6s cadence the
curve's outer tier (keep 1-of-10) produces kept gaps of 60s — BELOW the
120s event gap — so the CULL-02 gap cap never fires and a CULL-02 assertion
would pass vacuously. A 15s cadence pushes the outer tier's kept gap to
150s, forcing apply_gap_cap to fill spans, so this lock exercises the cap's
code path rather than passing by accident. Real detector cadence is
motion-triggered and not perfectly periodic, so a 15s-cadence event is a
faithful distribution member, not a contrived one.

Invariants pinned (each a named test with a docstring citing the
requirement):
  - CULL-02: every compacted event's kept images form a single cluster
    under MonitorAppweb's OWN group_events; no consecutive kept gap exceeds
    the imported EVENT_GAP_SECONDS.
  - CULL-05: no event's only image is deleted; first/last survive.
  - IDENT-04: composed filenames match EVENT_FILENAME_RE; the animal group
    equals species + parenthesized name; datetime prefix byte-for-byte.
  - IDEM-01/03: a second run over the same dir is a complete no-op.
  - IDEM-02: exactly one parenthetical marker per event; (UnNamed) and
    (No Name) remain distinct.
"""

import shutil
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import pytest

# Same bootstrap convention as test_parity.py / test_apply_cli.py: compactor
# project root on sys.path, and the sibling MonitorAppweb source tree too.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))

from MonitorApp.grouping import EVENT_FILENAME_RE, EVENT_GAP_SECONDS, group_events
from compactor.config import CullTier, CompactorConfig
from compactor.cull import apply_gap_cap, guarded_kept, select_kept
from compactor.grouping import set_events_dir
from compactor.pipeline import apply_events
from compactor.scanner import scan_events

# Fixed clock — deterministic within the module (test_pipeline.py convention).
# Events at BASE are settled at RUN_TIME (age >= 3 x EVENT_GAP_SECONDS).
RUN_TIME = datetime(2026, 12, 17, 12, 0, 0)
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 100  # valid JPEG SOI + padding

# The fixture's event distribution: (start datetime, image count, cadence s,
# animal). Start times are hours apart so same-label events on the same date
# never chain with each other (the web app's grouper chains on strict label
# equality + same date + gap <= EVENT_GAP_SECONDS).
EVENT_SPECS = [
    (datetime(2026, 12, 16, 6, 0, 0), 46, 6, "opossum"),    # median shape
    (datetime(2026, 12, 16, 12, 0, 0), 46, 6, "opossum"),   # median shape
    (datetime(2026, 12, 16, 18, 0, 0), 46, 6, "opossum"),   # median shape
    (datetime(2026, 12, 16, 22, 0, 0), 265, 15, "opossum"), # large + gap-cap path
    (datetime(2026, 12, 17, 2, 0, 0), 3, 6, "opossum"),      # small event
    (datetime(2026, 12, 17, 4, 0, 0), 46, 6, "cat"),          # (UnNamed) path
]


@pytest.fixture(autouse=True)
def restore_events_dir():
    """scan_events/set_events_dir mutate MonitorApp.config.EVENTS_DIR — restore it."""
    from MonitorApp import config as monitor_config

    original = monitor_config.EVENTS_DIR
    yield
    monitor_config.EVENTS_DIR = original


@pytest.fixture(autouse=True)
def force_unnamed_cats(monkeypatch):
    """Every cat identification fails -> (UnNamed) (D-02 fallback).

    The lock pins the (UnNamed) marker path (IDEM-02: (UnNamed) and
    (No Name) remain distinct) without any network dependence: the chat
    callable always raises a retryable ConnectionError, D-06 retries exhaust,
    and majority_vote([]) yields UNNAMED. Same injection pattern as
    test_pipeline.py::TestCatIdentification.
    """
    import compactor.identify as identify_mod

    def always_fail(**kwargs):
        raise ConnectionError("simulated unreachable Ollama")

    monkeypatch.setattr(identify_mod, "_build_chat", lambda cfg: always_fail)
    # Bypass the prompt-file check (the cat path still exercises the real
    # identify_event -> _probe_with_retry -> exhaustion -> UNNAMED chain).
    monkeypatch.setattr("compactor.pipeline.load_prompt_text", lambda cfg: "test prompt")


@pytest.fixture()
def realdata_dir():
    """The synthetic real-data-shaped events dir (see EVENT_SPECS)."""
    td = tempfile.mkdtemp(prefix="compactor_realdata_lock_")
    for start, count, cadence_s, animal in EVENT_SPECS:
        for i in range(count):
            dt = start + timedelta(seconds=cadence_s * i)
            name = dt.strftime("%Y%m%d_%H_%M_%S") + f" {animal}.jpg"
            (Path(td) / name).write_bytes(JPEG)
    yield td
    shutil.rmtree(td, ignore_errors=True)


def make_config(events_dir):
    """The shipped curve (1/1, 1/4, 1/6, 1/10); the audit log is pinned to an
    ABSOLUTE path inside the fixture dir so the test never writes to the cwd
    (resolve_audit_log uses an absolute path as-is)."""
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
        audit_log=str(Path(events_dir) / "audit.jsonl"),
    )


def _manifest(td):
    """The name -> size manifest (the IDEM-03 no-op instrument)."""
    return {p.name: p.stat().st_size for p in Path(td).iterdir() if p.is_file()}


def _post_apply_names(td):
    return sorted(p.name for p in Path(td).iterdir() if p.suffix == ".jpg")


class TestCull02GapCap:
    """CULL-02: every compacted event's kept images form a single cluster
    under MonitorAppweb's OWN group_events — no consecutive kept gap exceeds
    the imported EVENT_GAP_SECONDS. The load-bearing invariant; asserted with
    the web app's logic, never a reimplementation."""

    def test_kept_set_forms_single_cluster_no_gap_exceeds_event_gap(self, realdata_dir):
        cfg = make_config(realdata_dir)
        events = scan_events(cfg, RUN_TIME)
        # The fixture's shape: six events, exactly as specified.
        assert len(events) == len(EVENT_SPECS)
        report = apply_events(events, cfg, RUN_TIME)
        assert not report.errors, f"apply errors: {report.errors}"

        # Post-apply: the web app's OWN grouper sees the compacted dir.
        set_events_dir(realdata_dir)
        from MonitorApp.grouping import enumerate_events as web_enumerate

        post_clusters = group_events(web_enumerate(), with_members=True)

        # One cluster per event — no fragmentation, no merging.
        assert len(post_clusters) == len(EVENT_SPECS)

        # CULL-02 literal: no consecutive kept gap exceeds EVENT_GAP_SECONDS.
        for cluster in post_clusters:
            member_ts = sorted(m["timestamp"] for m in cluster["members"])
            dts = [datetime.strptime(t, "%Y%m%d_%H%M%S") for t in member_ts]
            for a, b in zip(dts, dts[1:]):
                assert (b - a).total_seconds() <= EVENT_GAP_SECONDS, (
                    f"kept gap exceeds EVENT_GAP_SECONDS ({EVENT_GAP_SECONDS}s) "
                    f"in cluster {cluster['start_ts']}"
                )

    def test_gap_cap_code_path_is_exercised_not_vacuous(self, realdata_dir):
        """The 265-image event's PURE curve projection has kept gaps > the
        event gap; the applied result does not. This pins that apply_gap_cap
        actually fired — a future phase that removes the cap goes red here
        even though the literal gap assertion above could pass vacuously."""
        cfg = make_config(realdata_dir)
        events = scan_events(cfg, RUN_TIME)
        large = max(events, key=lambda e: e.event_count)
        assert large.event_count == 265

        timestamps = [m["datetime"] for m in large.members]
        # The pure curve WITHOUT the cap: the outer tier (keep 1-of-10) at a
        # 15s cadence produces 150s kept gaps — strictly greater than the gap.
        raw_kept = select_kept(timestamps, cfg.cull_curve)
        raw_ts = [timestamps[i] for i in raw_kept]
        raw_gaps = [(b - a).total_seconds() for a, b in zip(raw_ts, raw_ts[1:])]
        assert max(raw_gaps) > EVENT_GAP_SECONDS, (
            "fixture premise broken: the raw curve projection must have gaps "
            "> EVENT_GAP_SECONDS for the cap to be load-bearing"
        )

        # The applied result: the cap filled the spans, so no gap exceeds it.
        report = apply_events(events, cfg, RUN_TIME)
        assert not report.errors
        set_events_dir(realdata_dir)
        from MonitorApp.grouping import enumerate_events as web_enumerate

        post = group_events(web_enumerate(), with_members=True)
        large_post = max(post, key=lambda c: c["event_count"])
        member_ts = sorted(m["timestamp"] for m in large_post["members"])
        dts = [datetime.strptime(t, "%Y%m%d_%H%M%S") for t in member_ts]
        gaps = [(b - a).total_seconds() for a, b in zip(dts, dts[1:])]
        assert max(gaps) <= EVENT_GAP_SECONDS
        # The cap ADDED files back (filled the culled spans) — the applied
        # kept set is strictly larger than the raw curve projection.
        assert large_post["event_count"] > len(raw_kept)


class TestCull05Guards:
    """CULL-05: no event's only image is deleted; the first and last image
    of every event survive."""

    def test_first_and_last_survive_every_event(self, realdata_dir):
        cfg = make_config(realdata_dir)
        events = scan_events(cfg, RUN_TIME)
        # Pre-apply membership via the scanner — the pipeline's own route.
        pre_membership = {
            ev.start_ts: sorted(m["timestamp"] for m in ev.members) for ev in events
        }
        report = apply_events(events, cfg, RUN_TIME)
        assert not report.errors

        post_ts = set()
        for n in _post_apply_names(realdata_dir):
            m = EVENT_FILENAME_RE.match(n)
            assert m is not None
            post_ts.add(f"{m.group(1)}_{m.group(2)}{m.group(3)}{m.group(4)}")

        for start_ts, member_ts in pre_membership.items():
            # No event lost its only image: every event retains >= 1 image.
            assert any(t in post_ts for t in member_ts), (
                f"event {start_ts} lost ALL of its images"
            )
            # Boundary images (first and last) survive.
            assert member_ts[0] in post_ts, f"event {start_ts}: first image deleted"
            assert member_ts[-1] in post_ts, f"event {start_ts}: last image deleted"

    def test_small_event_keeps_all_images(self, realdata_dir):
        """The 3-image event sits entirely in the keep-all tier (distance
        <= 60s): all three images survive, marked."""
        cfg = make_config(realdata_dir)
        events = scan_events(cfg, RUN_TIME)
        report = apply_events(events, cfg, RUN_TIME)
        assert not report.errors
        small = next(ev for ev in events if ev.event_count == 3)
        row = next(r for r in report.events if r.date_str == small.date_str
                   and r.animal == small.animal and r.images == 3)
        assert row.status == "processed"
        assert row.kept == 3 and row.culled == 0
        # All three of the small event's original timestamps survive, marked.
        post_ts = set()
        for n in _post_apply_names(realdata_dir):
            m = EVENT_FILENAME_RE.match(n)
            post_ts.add(f"{m.group(1)}_{m.group(2)}{m.group(3)}{m.group(4)}")
        small_ts = sorted(m["timestamp"] for m in small.members)
        assert all(t in post_ts for t in small_ts), (
            f"small event lost images: {small_ts}"
        )


class TestIdent04RoundTrip:
    """IDENT-04: every composed filename matches EVENT_FILENAME_RE and its
    captured animal group equals the species plus the parenthesized name;
    the datetime prefix is byte-for-byte the original."""

    def test_composed_names_round_trip_and_prefix_byte_identical(self, realdata_dir):
        cfg = make_config(realdata_dir)
        events = scan_events(cfg, RUN_TIME)
        pre_prefixes = {
            Path(m["name"]).stem.split(" ", 1)[0]
            for ev in events
            for m in ev.members
        }
        report = apply_events(events, cfg, RUN_TIME)
        assert not report.errors

        post_names = _post_apply_names(realdata_dir)
        assert post_names, "post-apply files exist"
        for n in post_names:
            m = EVENT_FILENAME_RE.match(n)
            assert m is not None, f"composed name breaks EVENT_FILENAME_RE: {n}"
            # group(5) is the animal group: species + parenthesized name.
            label = m.group(5)
            assert "(" in label and label.endswith(")"), f"marker shape: {n}"
            # The datetime prefix is byte-for-byte the original.
            prefix = n.split(" ", 1)[0]
            assert prefix in pre_prefixes, f"prefix not byte-identical: {n}"

        # The exact composed labels: opossum events are (No Name) (never
        # named, IDENT-02); the cat event is (UnNamed) (D-02 fallback).
        labels = {EVENT_FILENAME_RE.match(n).group(5) for n in post_names}
        assert labels == {"opossum (No Name)", "cat (UnNamed)"}, f"labels: {labels}"


class TestIdem01Idem03:
    """IDEM-01/03: a second run over the same synthetic dir is a complete
    no-op — filename-as-state: every kept file carries the parenthetical
    marker, so is_uncompacted() skips every event."""

    def test_second_run_is_complete_no_op(self, realdata_dir):
        cfg = make_config(realdata_dir)

        events1 = scan_events(cfg, RUN_TIME)
        report1 = apply_events(events1, cfg, RUN_TIME)
        assert not report1.errors
        assert any(r.status == "processed" for r in report1.events), (
            "first run must mutate"
        )
        snap1 = _manifest(realdata_dir)
        assert len(snap1) < sum(count for _, count, _, _ in EVENT_SPECS), (
            "first run culled redundant images"
        )

        events2 = scan_events(cfg, RUN_TIME)
        report2 = apply_events(events2, cfg, RUN_TIME)
        snap2 = _manifest(realdata_dir)

        assert snap1 == snap2, "second run must change nothing"
        assert not report2.errors
        assert not any(r.status == "processed" for r in report2.events), (
            "second run must not re-process any event"
        )


class TestIdem02Markers:
    """IDEM-02: every processed event carries exactly one parenthetical
    marker; (UnNamed) and (No Name) remain distinct — they never collapse
    into one string (D-11)."""

    def test_exactly_one_marker_and_markers_distinct(self, realdata_dir):
        cfg = make_config(realdata_dir)
        events = scan_events(cfg, RUN_TIME)
        report = apply_events(events, cfg, RUN_TIME)
        assert not report.errors

        post_names = _post_apply_names(realdata_dir)
        assert post_names
        for n in post_names:
            assert n.count("(") == 1, f"exactly one open paren: {n}"
            assert n.count(")") == 1, f"exactly one close paren: {n}"

        # The two marker strings remain distinct and both are present.
        markers = set()
        for n in post_names:
            label = EVENT_FILENAME_RE.match(n).group(5)
            markers.add(label[label.index("("):])
        assert markers == {"(No Name)", "(UnNamed)"}, f"markers: {markers}"
        assert "(No Name)" != "(UnNamed)"
