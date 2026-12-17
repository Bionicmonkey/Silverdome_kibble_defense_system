"""Structured end-of-run report tests (SAFE-02, D-08/D-09).

D-08: console-only — format_run_report returns a string; no file is written.
D-09: per-event counts at EventRow granularity.

The Totals line MUST carry the four SAFE-02 quantities: events processed,
images would be culled, events skipped (in-progress), errors.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))

from compactor.config import CullTier
from compactor.grouping import EVENT_GAP_SECONDS
from compactor.report import (
    EventRow,
    RunReport,
    format_cull_curve_summary,
    format_run_report,
)

SHIPPED_CONFIG = PROJECT_ROOT / "compactor.json"


def make_report(events=None, errors=None, settling_threshold=None, dry_run=True):
    if settling_threshold is None:
        settling_threshold = 3 * EVENT_GAP_SECONDS
    return RunReport(
        run_time="2026-12-17T12:00:00",
        events_dir="C:/AnimalDetectorRoot/events",
        dry_run=dry_run,
        settling_threshold=settling_threshold,
        cull_curve_summary=format_cull_curve_summary(
            [CullTier(60, 1), CullTier(240, 4), CullTier(480, 6), CullTier(None, 10)]
        ),
        events=events or [],
        errors=errors or [],
    )


class TestFormatRunReport:
    def test_header_states_dry_run(self):
        out = format_run_report(make_report())
        assert "=== Compactor Run Report — DRY RUN (no files modified) ===" in out

    def test_per_event_line_shape(self):
        """D-09: per-event line carries images/would_cull/kept/status."""
        row = EventRow(
            date_str="20261217", animal="cat", images=5,
            would_cull=2, kept=3, status="processed",
        )
        out = format_run_report(make_report(events=[row]))
        assert "20261217 | cat | images=5 | would_cull=2 | kept=3 | processed" in out

    def test_totals_line_carries_four_safe02_quantities(self):
        rows = [
            EventRow("20261217", "cat", 5, 2, 3, "processed"),
            EventRow("20261217", "dog", 3, 1, 2, "skipped-in-progress"),
            EventRow("20261217", "owl", 1, 0, 0, "error"),
        ]
        out = format_run_report(make_report(events=rows, errors=["20261217 owl: boom"]))
        assert (
            "Events processed: 1 | Events skipped (in-progress): 1 | "
            "Images would be culled: 2 | Errors: 1" in out
        )

    def test_culled_total_counts_processed_rows_only(self):
        """Skipped-in-progress events are NOT culled (SAFE-04 semantics)."""
        rows = [
            EventRow("20261217", "cat", 5, 2, 3, "processed"),
            EventRow("20261217", "dog", 9, 7, 2, "skipped-in-progress"),
        ]
        out = format_run_report(make_report(events=rows))
        assert "Images would be culled: 2" in out, "dog's would_cull=7 must be excluded"

    def test_errors_section_lists_errors_and_none_when_empty(self):
        out = format_run_report(
            make_report(errors=["20261217 owl: boom", "20261217 fox: bang"])
        )
        assert "--- Errors ---" in out
        assert "20261217 owl: boom" in out
        assert "20261217 fox: bang" in out

        out_empty = format_run_report(make_report())
        assert "--- Errors ---\n(none)" in out_empty

    def test_settling_label_derived_default(self):
        """D-07: the derived default is labelled 3 x EVENT_GAP_SECONDS."""
        out = format_run_report(make_report(settling_threshold=3 * EVENT_GAP_SECONDS))
        assert f"3 x EVENT_GAP_SECONDS={EVENT_GAP_SECONDS}" in out

    def test_settling_label_explicit(self):
        out = format_run_report(make_report(settling_threshold=42))
        assert "42s (explicit)" in out

    def test_cull_curve_summary_shape(self):
        curve = [CullTier(60, 1), CullTier(240, 4), CullTier(480, 6), CullTier(None, 10)]
        assert format_cull_curve_summary(curve) == (
            "<=60s keep 1/1 | <=240s keep 1/4 | <=480s keep 1/6 | >480s keep 1/10"
        )


class TestCliWiring:
    def test_cli_run_produces_totals_line(self, tmp_path, capsys):
        """End-to-end: main() against an empty dir prints the SAFE-02 Totals line."""
        from compactor.cli import main

        rc = main(["--config", str(SHIPPED_CONFIG), "--events-dir", str(tmp_path)])
        assert rc == 0
        out = capsys.readouterr().out
        assert (
            "Events processed: 0 | Events skipped (in-progress): 0 | "
            "Images would be culled: 0 | Errors: 0" in out
        )
