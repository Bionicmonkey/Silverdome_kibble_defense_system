# Deferred Items — Phase 01 (Foundation & Grouping Seam)

Out-of-scope discoveries logged during Plan 01-01 execution (not fixed per scope-boundary rules).

## Pre-existing MonitorAppweb test failures (5) — stale template-structure tests

**Found during:** Plan 01-01 Task 1 verification (`pytest MonitorAppweb/tests/`)
**Status:** PRE-EXISTING at base commit a4bd37a — verified via `git show a4bd37a:` that the
templates lack the strings these tests assert. Plan 01-01 changes add ZERO new failures
(38 passed / 5 failed, identical failure set at base).

**Why deferred:** These test the timeline/dashboard UI features attributed to "Plan 02-03"
in test docstrings — UI work outside Plan 01-01's grouping-seam scope. Fixing them means
either updating stale test expectations or implementing missing template features; both are
out of scope for this plan.

**Impact on plan gates:** Plan 01-01 Task 1 verify says "MonitorAppweb full test suite exits 0".
That gate cannot pass at base; the seam-relevant tests (TestGroupEvents,
TestConsensusLabelGrouping, TestApiEvents, TestEventImages — 38 tests) ALL pass.

**Acknowledged at v1.0 milestone close (2026-12-18):** pre-existing and out of scope for the
compactor milestone — carried forward as MonitorAppweb maintenance debt, not compactor gaps.
Each item below is marked `status: acknowledged`. (The audit CLI writer cannot annotate GFM
table rows, so the original table was converted to per-item entries to record the acknowledgment.)

### test_app.py::TestDashboard::test_dashboard_rendered
- Expects "Feeder Dashboard" in dashboard.html; template title is "Silver Dome · Kibble Defender"
- **Status:** acknowledged

### test_events.py::TestTimelineTemplate::test_timeline_has_detail_panel_element
- Expects "event-detail"/"#event-detail" + "image-grid" in timeline.html; 0 matches
- **Status:** acknowledged

### test_events.py::TestTimelineTemplate::test_timeline_has_show_event_detail_function
- Expects "showEventDetail" in timeline.html; 0 matches
- **Status:** acknowledged

### test_events.py::TestTimelineAutoRefresh::test_timeline_has_scroll_preservation
- Expects scrollY/savedScrollY AND scrollTo; only one present
- **Status:** acknowledged

### test_events.py::TestTimelineAutoRefresh::test_timeline_has_filter_state_preservation
- Expects "filterAnimal"/"filterType"; 0 matches
- **Status:** acknowledged