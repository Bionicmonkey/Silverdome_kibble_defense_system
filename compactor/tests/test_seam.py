"""Seam tests for the compactor <-> MonitorAppweb grouping boundary.

GROUP-01: the compactor groups events via MonitorAppweb's IMPORTED logic —
zero reimplementation. These tests pin the seam: MonitorApp.grouping must
exist as a pure module (no Flask, no import-time side effects) and
MonitorApp.app must re-export the SAME function objects, not copies.

Conventions mirror MonitorAppweb/tests/test_events.py: project root on
sys.path, tempfile synthetic fixtures, no dependency on real data.
"""

import importlib.util
import sys
from pathlib import Path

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