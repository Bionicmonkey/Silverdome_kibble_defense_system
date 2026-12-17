"""Seam tests for the compactor <-> MonitorAppweb grouping boundary.

GROUP-01: the compactor groups events via MonitorAppweb's IMPORTED logic —
zero reimplementation. These tests pin the seam: MonitorApp.grouping must
exist as a pure module (no Flask, no import-time side effects),
MonitorApp.app must re-export the SAME function objects (not copies),
compactor/grouping.py must be the ONLY MonitorApp import site, and the
compactor's scan must produce clusters IDENTICAL to MonitorAppweb's own
grouper on synthetic data.

GROUP-02: the event gap is imported (EVENT_GAP_SECONDS), never hardcoded —
no literal "120" in scanner.py / cull.py / grouping.py / pipeline.py.

GROUP-03: label normalization is reused via the enumeration choke point.

Conventions mirror MonitorAppweb/tests/test_events.py: project root on
sys.path, tempfile synthetic fixtures, no dependency on real data.
"""

import importlib.util
import re
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

# Ensure the compactor package root is importable and — before the editable
# install exists — the sibling MonitorAppweb source tree too. After the
# editable install (Plan 01-01 Task 2) the bootstrap is redundant but harmless.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))


class TestSeamIdentity:
    """D-01: MonitorApp.grouping is the pure seam; app.py re-exports it."""

    def test_grouping_module_exists(self):
        """MonitorApp.grouping must exist as an importable pure module."""
        spec = importlib.util.find_spec("MonitorApp.grouping")
        assert spec is not None, (
            "MonitorApp.grouping must exist (D-01 extraction from app.py)"
        )

    def test_app_reexports_grouping(self):
        """app.py re-exports the SAME objects, not copies (identity)."""
        from MonitorApp.app import group_events as app_group_events
        from MonitorApp.app import enumerate_events as app_enumerate
        from MonitorApp.app import normalize_animal_label as app_normalize
        from MonitorApp.app import EVENT_GAP_SECONDS as app_gap

        from MonitorApp.grouping import group_events
        from MonitorApp.grouping import enumerate_events
        from MonitorApp.grouping import normalize_animal_label
        from MonitorApp.grouping import EVENT_GAP_SECONDS

        assert app_group_events is group_events
        assert app_enumerate is enumerate_events
        assert app_normalize is normalize_animal_label
        assert app_gap == EVENT_GAP_SECONDS

    def test_grouping_module_has_no_flask_import(self):
        """grouping.py is the pure seam: zero Flask imports (GROUP-01)."""
        import MonitorApp.grouping as g

        source = Path(g.__file__).read_text(encoding="utf-8")
        for line in source.splitlines():
            stripped = line.strip()
            assert not stripped.startswith("import flask"), stripped
            assert not stripped.startswith("from flask"), stripped

    def test_group_events_with_members_attaches_chronological_members(self):
        """with_members=True attaches each cluster's entry dicts, chronological.

        Default (with_members=False) must keep the existing cluster keys
        unchanged so MonitorAppweb's /api/events output is byte-identical.
        """
        from datetime import datetime

        from MonitorApp.grouping import group_events

        def entry(ts_str, animal="opossum"):
            dt = datetime.strptime(ts_str, "%Y%m%d_%H%M%S")
            return {
                "name": f"{ts_str} {animal}.jpg",
                "date_str": ts_str[:8],
                "timestamp": ts_str,
                "datetime": dt,
                "animal": animal,
            }

        # Newest-first input (enumerate_events order) — grouping is order-agnostic.
        # All three entries sit within EVENT_GAP_SECONDS of each other (24s, 30s
        # gaps), so they form ONE cluster.
        entries = [
            entry("20261112_045940"),
            entry("20261112_045910"),
            entry("20261112_045846"),
        ]

        default_clusters = group_events(entries)
        assert "members" not in default_clusters[0], (
            "default call must not gain a members key (backward compat)"
        )

        member_clusters = group_events(entries, with_members=True)
        assert len(member_clusters) == 1
        members = member_clusters[0]["members"]
        assert len(members) == 3
        stamps = [m["timestamp"] for m in members]
        assert stamps == sorted(stamps), "members must be chronological"
        # Existing cluster keys unchanged.
        assert member_clusters[0]["event_count"] == 3
        assert member_clusters[0]["start_ts"] == "20261112_045846"
        assert member_clusters[0]["end_ts"] == "20261112_045940"


class TestGapConstantPurity:
    """GROUP-02: the event gap is imported, never hardcoded."""

    def test_no_literal_gap_in_compactor(self):
        """scanner.py, cull.py, grouping.py, pipeline.py contain no literal '120'."""
        for name in ("scanner.py", "cull.py", "grouping.py", "pipeline.py"):
            source = (PROJECT_ROOT / "compactor" / name).read_text(encoding="utf-8")
            assert "120" not in source, (
                f"compactor/{name} contains literal '120' — the gap must be "
                "imported as EVENT_GAP_SECONDS (GROUP-02)"
            )


class TestLabelNormalization:
    """GROUP-03: variant suffixes collapse via the seam's choke point."""

    def test_normalize_variant_suffix(self):
        from compactor.grouping import normalize_animal_label

        assert normalize_animal_label("opossum_consensus") == "opossum"
        assert normalize_animal_label("opossum") == "opossum"
        # Guard: a label that IS the suffix is never stripped to empty.
        assert normalize_animal_label("_consensus") == "_consensus"


class TestSeamOnlyImportSite:
    """GROUP-01: compactor/grouping.py is the ONLY MonitorApp import site."""

    def test_seam_is_only_monitorapp_import(self):
        pattern = re.compile(r"^\s*(import|from)\s+MonitorApp\b", re.MULTILINE)
        offenders = []
        for py_file in sorted((PROJECT_ROOT / "compactor").glob("*.py")):
            if pattern.search(py_file.read_text(encoding="utf-8")):
                offenders.append(py_file.name)
        assert offenders == ["grouping.py"], (
            f"unexpected MonitorApp import sites: {offenders}"
        )


class TestGroupingParitySynthetic:
    """GROUP-01 parity: compactor scan == MonitorAppweb group_events.

    Synthetic 6-file burst mirroring MonitorAppweb test_events.py conventions:
    opossum x3 within the gap, cat x2, next-day dog.
    """

    @pytest.fixture()
    def synthetic_events_dir(self):
        """Temp dir with the synthetic burst; points the seam at it, restores after."""
        from MonitorApp import config as monitor_config
        from compactor.grouping import set_events_dir

        td = tempfile.mkdtemp(prefix="compactor_parity_")
        jpeg_data = b"\xff\xd8\xff\xe0" + b"\x00" * 100  # valid JPEG SOI + padding

        event_names = [
            "20261112_04_58_46 opossum.jpg",  # t=04:58:46
            "20261112_04_59_10 opossum.jpg",  # +24s  -> same cluster
            "20261112_04_59_40 opossum.jpg",  # +30s  -> same cluster
            "20261112_06_10_00 cat.jpg",      # new cluster (animal change)
            "20261112_06_11_15 cat.jpg",      # +75s  -> same cat cluster
            "20261113_08_00_00 dog.jpg",      # next day -> own cluster
        ]
        for n in event_names:
            (Path(td) / n).write_bytes(jpeg_data)

        original = monitor_config.EVENTS_DIR
        set_events_dir(td)
        yield td
        monitor_config.EVENTS_DIR = original
        shutil.rmtree(td, ignore_errors=True)

    def test_grouping_parity_synthetic(self, synthetic_events_dir):
        from datetime import datetime

        from compactor.config import CullTier, CompactorConfig
        from compactor.grouping import enumerate_events, group_events
        from compactor.scanner import scan_events

        cfg = CompactorConfig(
            events_dir=synthetic_events_dir,
            settling_threshold_seconds=None,
            cull_curve=[
                CullTier(60, 1),
                CullTier(240, 4),
                CullTier(480, 6),
                CullTier(None, 10),
            ],
            probe_count=3,
            ollama_endpoint="http://127.0.0.1:11434",
            ollama_model="qwencritter25",
            ollama_timeout_seconds=120,
            ollama_keep_alive="5m",
            ollama_num_ctx=None,
        )

        # Synthetic events are from 2026-11-12/13 — long settled at run time.
        scanned = scan_events(cfg, datetime.now())
        reference = group_events(enumerate_events())

        def scan_key(ev):
            return (ev.start_ts, ev.end_ts, ev.animal, ev.event_count)

        assert sorted(scan_key(e) for e in scanned) == sorted(
            (c["start_ts"], c["end_ts"], c["animal"], c["event_count"])
            for c in reference
        ), "compactor scan must EXACTLY equal MonitorAppweb's grouper output"

        # Expected synthetic clustering: opossum x3 (within gap), cat x2, dog x1.
        assert len(scanned) == 3
        assert sorted(e.animal for e in scanned) == ["cat", "dog", "opossum"]

        opossum = next(e for e in scanned if e.animal == "opossum")
        assert opossum.event_count == 3
        assert opossum.start_ts == "20261112_045846"
        assert opossum.end_ts == "20261112_045940"
        # Members attached chronologically (the compactor's membership route).
        stamps = [m["timestamp"] for m in opossum.members]
        assert stamps == sorted(stamps)
        assert len(opossum.members) == 3