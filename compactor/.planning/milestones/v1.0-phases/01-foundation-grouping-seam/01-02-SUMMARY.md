---
phase: 01-foundation-grouping-seam
plan: 02
subsystem: safety-rails
tags: [python, settling-filter, safe-02, safe-04, conf-02, conf-03, config-validation, report, tdd]

# Dependency graph
requires:
  - phase: 01-01
    provides: "MonitorApp.grouping seam (EVENT_GAP_SECONDS, enumerate_events, group_events with_members), compactor.scanner.scan_events, compactor.config (ConfigError, effective_settling_threshold, CullTier/CompactorConfig), compactor.cull.select_kept, compactor.cli pipeline"
provides:
  - "scanner.is_settled(event, run_time, threshold_seconds) + scan_events(cfg, run_time) — settling filter (SAFE-04): events whose newest image is younger than the threshold are flagged in_progress; skipped events are STILL returned"
  - "Default settling threshold = 3 x imported EVENT_GAP_SECONDS (D-07) — no literal 120/360 in scanner.py (grep = 0)"
  - "report.RunReport/EventRow/format_run_report/format_cull_curve_summary — structured console report (SAFE-02): per-event status (processed | skipped-in-progress | error), Totals line with the four quantities, Errors section"
  - "config.validate_config(cfg) — single value-validation source of truth (CONF-02/03); ollama.endpoint default http://192.168.1.186:11434"
  - "cli.py — per-event error isolation (one bad event never aborts the run)"
  - "32 new tests (test_settling 13, test_report 9, test_config_validation 10); suite 27 -> 59"
affects: [01-03 (naming/renaming consumes report + settling), phase-02 (deletion wires the settling filter as the race guard; report Totals becomes the audit surface)]

# Actuals (#2632) — pairs with the plan's `estimate` (tokens: 60000) to calibrate future estimates.
# Same estimateTokens scale (chars/4 over the realized diff), never a harness token count.
actuals:
  tokens: 11015    # 44,060 diff chars / 4 over the realized diff (af102c2..HEAD)
  tasks: 4
  commits: 4       # MEASURED: git rev-list --count af102c2..HEAD

# Tech tracking
tech-stack:
  added: []   # No new libraries — pytest 9.2.0 + Python 3.11 venv from Plan 01-01
  patterns:
    - "Settling semantics pinned for Phase 2: age measured from filename-derived member datetimes vs a single run_time; boundary age==threshold is SETTLED (skip only when STRICTLY younger)"
    - "Per-event error isolation: cli.py wraps each event in try/except — one bad event lands in Errors, the run continues"
    - "validate_config(cfg) is the single value-validation source of truth; load_config does parse+shape+defaults then delegates"
    - "TDD RED->GREEN for the settling filter (22e18d4 -> 92e6a10), classifier verdict RED_EVIDENCE_OK"

key-files:
  created:
    - "compactor/tests/test_settling.py"
    - "compactor/tests/test_report.py"
    - "compactor/tests/test_config_validation.py"
  modified:
    - "compactor/compactor/scanner.py"
    - "compactor/compactor/report.py"
    - "compactor/compactor/config.py"
    - "compactor/compactor/cli.py"
    - "compactor/tests/test_seam.py"
    - "compactor/tests/test_config.py"

key-decisions:
  - "SAFE-04 boundary: age == threshold is SETTLED (processed) — skip only when STRICTLY younger; pinned by test_age_exactly_threshold_is_settled"
  - "'Images would be culled' Totals counts PROCESSED rows only — skipped-in-progress events are not culled (pins the SAFE-04 semantics Phase 2's deletion relies on)"
  - "D-07 monkeypatch targets compactor.config.EVENT_GAP_SECONDS (the binding effective_settling_threshold reads) — Python import-time binding means patching MonitorApp.grouping's name would NOT propagate; the 3x derivation is still proven"
  - "validate_config extracted as the single value-validation source of truth (plan Task 3); load_config retains parse + shape checks + defaults"
  - "ollama.endpoint default changed 127.0.0.1 -> 192.168.1.186:11434 (CONF-02, matches newdetector's system.json)"

patterns-established:
  - "Settling filter is read-only in Phase 1 (reporting only); becomes the Phase 2 race guard — semantics pinned now"
  - "Console report is the Phase 1 audit surface (D-08); file audit log deferred to Phase 2"

requirements-completed: [SAFE-02, SAFE-04, CONF-02, CONF-03]

coverage:
  - id: D1
    description: "Settling filter (SAFE-04): in-progress events flagged skipped, settled processed, boundary age==threshold processed, default == 3x imported gap (monkeypatch proof), explicit 0 disables skipping"
    requirement: "SAFE-04"
    verification:
      - kind: unit
        ref: "compactor/tests/test_settling.py (TestIsSettledUnit, TestScanEventsSettling, TestDefaultThresholdDerivation)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Structured report (SAFE-02): Totals line carries events processed / images would be culled / events skipped / errors; per-event status column; console-only (D-08)"
    requirement: "SAFE-02"
    verification:
      - kind: unit
        ref: "compactor/tests/test_report.py (TestFormatRunReport, TestCliWiring)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Config validation surface (CONF-02/03): every invalid shape raises ConfigError naming the key; endpoint default 192.168.1.186:11434; curve/settling/probe_count tunable by JSON alone (mutation proof)"
    requirement: "CONF-02, CONF-03"
    verification:
      - kind: unit
        ref: "compactor/tests/test_config_validation.py (TestValidationRules, TestDefaults, TestJsonOnlyTunability)"
        status: pass
    human_judgment: false
  - id: D4
    description: "Full regression + real-data settling no-op: 59 compactor tests green; MonitorAppweb failure set UNCHANGED (5 pre-existing); real-data run 92 processed / 0 skipped / 0 errors; zero-modification manifest diff EMPTY"
    requirement: ""
    verification:
      - kind: e2e
        ref: ".planning/phases/01-foundation-grouping-seam/01-02-realdata-run.txt + 01-02-pre/post-manifest.txt (diff empty)"
        status: pass
    human_judgment: false

# Metrics
duration: 25min
completed: 2026-12-17
status: complete
---

# Phase 01 Plan 02: Foundation & Grouping Seam — Safety Rails Summary

**Settling filter (SAFE-04), structured console report (SAFE-02), and the complete fail-fast config validation surface (CONF-02/03) — with the default settling threshold derived as 3x the imported EVENT_GAP_SECONDS (never a literal), proven on the real 6,183-file folder with 0 skipped and a zero-modification manifest diff EMPTY.**

## Performance

- **Duration:** 25 min (1,519 s wall)
- **Started:** 2026-12-17T19:55:51Z
- **Completed:** 2026-12-17T20:21:10Z
- **Tasks:** 4/4
- **Files modified:** 9 (3 created, 6 modified) + evidence artifacts in .planning (gitignored, delivered by copy)

## Accomplishments

- **Settling filter (SAFE-04) is TDD-proven:** `is_settled(event, run_time, threshold_seconds)` flags events whose newest image is younger than the threshold as `in_progress`; boundary age==threshold is SETTLED (skip only when strictly younger); skipped events are STILL returned (SAFE-04 visibility). Default threshold = 3 x imported EVENT_GAP_SECONDS — the monkeypatch proof shows gap 200 -> threshold 600 with zero code edits (D-07). No literal 120/360 in scanner.py (grep = 0).
- **Structured console report (SAFE-02):** RunReport/EventRow with per-event status (processed | skipped-in-progress | error); the Totals line carries all four quantities; per-event error isolation in cli.py (one bad event never aborts the run). Console-only (D-08) — no file artifact.
- **Complete config validation surface (CONF-02/03):** `validate_config(cfg)` is the single value-validation source of truth; every invalid shape raises ConfigError naming the offending key; ollama.endpoint default now http://192.168.1.186:11434; the mutation test proves curve/settling/probe_count are tunable by editing compactor.json alone.
- **Full regression green:** 59 compactor tests pass; the MonitorAppweb failure set is UNCHANGED from base (5 pre-existing stale-template tests, 38 pass — no seam regression); real-data run: 92 events processed, 0 skipped, 0 errors; zero-modification manifest diff EMPTY (6,183 files).

## Task Commits

Each task was committed atomically:

1. **Task 1: Settling filter (TDD)** - `22e18d4` (test: RED) -> `92e6a10` (feat: GREEN)
2. **Task 2: Structured end-of-run report** - `9e439a9` (feat)
3. **Task 3: Config validation surface** - `f5f8d98` (feat)
4. **Task 4: Full regression + real-data check** - no code commit (all gates green); evidence artifacts delivered to the main-tree phase dir

**Plan metadata:** SUMMARY.md itself is gitignored (`.planning/`); delivery is the copy to `C:\AnimalDetectorRoot\compactor\.planning\phases\01-foundation-grouping-seam\`.

## TDD Gate Compliance

Task 1 carried `tdd="true"`. RED commit `22e18d4` (test) precedes GREEN commit `92e6a10` (feat) in commit ancestry. RED evidence: classifier verdict `RED_EVIDENCE_OK` — 11 target tests failed on the planned missing behavior (`is_settled` absent, `scan_events` one-arg), 0 collection errors. Evidence preserved in `.planning/tdd-evidence/` (worktree): red-evidence-record.json + JUnit XML + console output.

## Files Created/Modified

- `compactor/compactor/scanner.py` - MODIFIED; `is_settled()` + `scan_events(cfg, run_time)` settling filter (SAFE-04)
- `compactor/compactor/report.py` - MODIFIED; RunReport/EventRow/format_run_report/format_cull_curve_summary (SAFE-02)
- `compactor/compactor/config.py` - MODIFIED; `validate_config()` extracted; endpoint default 192.168.1.186:11434 (CONF-02/03)
- `compactor/compactor/cli.py` - MODIFIED; wires settling + full report + per-event error isolation
- `compactor/tests/test_settling.py` - NEW; 13 tests (settling semantics, D-07 derivation)
- `compactor/tests/test_report.py` - NEW; 9 tests (report shape, totals, CLI wiring)
- `compactor/tests/test_config_validation.py` - NEW; 10 tests (one per rule + tunability proof)
- `compactor/tests/test_seam.py` - MODIFIED; scan_events call site updated for the new signature
- `compactor/tests/test_config.py` - MODIFIED; Totals assertion updated for the new report format

## Decisions Made

- **SAFE-04 boundary:** age == threshold is SETTLED (processed); skip only when STRICTLY younger. Pinned by test.
- **"Images would be culled" counts PROCESSED rows only:** skipped-in-progress events are not culled — this pins the SAFE-04 semantics Phase 2's deletion will rely on (the settling filter becomes the race guard).
- **D-07 monkeypatch target:** the test patches `compactor.config.EVENT_GAP_SECONDS` (the binding `effective_settling_threshold` actually reads). Python binds `from compactor.grouping import EVENT_GAP_SECONDS` at import time, so patching MonitorApp.grouping's name would NOT propagate — the derivation (3x the imported constant, never a literal) is still proven.
- **validate_config extracted** as the single value-validation source of truth (plan Task 3); load_config retains parse + shape checks + defaults.
- **endpoint default** changed 127.0.0.1 -> 192.168.1.186:11434 (CONF-02, matches newdetector's system.json).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Existing call sites broke on the scan_events signature / report format change**
- **Found during:** Task 1 (GREEN) and Task 2
- **Issue:** `scan_events(cfg)` became `scan_events(cfg, run_time)` (required param); the report Totals line changed from "Events: 0" to "Events processed: 0 | ...". Two existing tests called the old shapes.
- **Fix:** Updated test_seam.py's parity call site (passes datetime.now()) and test_config.py's Totals assertion. Both are necessary consequences of the planned breaking changes, not scope creep.
- **Committed in:** `92e6a10`, `9e439a9`

**2. [Rule 3 - Blocking] Plan's D-07 test instruction (monkeypatch MonitorApp.grouping.EVENT_GAP_SECONDS) is unachievable as written**
- **Found during:** Task 1 (RED)
- **Issue:** Python binds `from compactor.grouping import EVENT_GAP_SECONDS` at import time; patching MonitorApp.grouping's name would NOT propagate to compactor.config's binding.
- **Fix:** The test monkeypatches `compactor.config.EVENT_GAP_SECONDS` (the binding effective_settling_threshold reads) and asserts the import chain is intact first. The D-07 guarantee (threshold = 3x the imported constant, never a literal) is fully proven.
- **Committed in:** `22e18d4`

---

**Total deviations:** 2 auto-fixed (1 Rule 1, 1 Rule 3)
**Impact on plan:** Both necessary for correctness/completion. No scope creep.

## Issues Encountered

- **5 PRE-EXISTING MonitorAppweb test failures** (test_dashboard_rendered + 4 timeline template tests): failure set UNCHANGED from base a4bd37a (38 pass / 5 fail, identical set) — documented in deferred-items.md, NOT fixed (scope boundary). No seam regression from this plan.
- **Plan's Task 4 assumption "newest images are from 2026-12-04" was stale:** the detector wrote 2026-12-17 files (newest 3.4h old at run time). All events still settled (>> 360s threshold) -> 0 skipped, as the plan requires.
- **Write/Edit tools are worktree-restricted:** .planning artifacts staged in the worktree and copied to the main tree via Bash `cp` (01-01 precedent).

## Known Stubs

None blocking. Plan-scoped deferrals (intentional, tracked):
- `report.RunReport.errors` — always empty in Phase 1 (no destructive ops exist); populated by the per-event error isolation path when Phase 2 adds deletion.
- Settling filter affects REPORTING only in Phase 1 (no deletion); becomes the Phase 2 race guard — semantics pinned now (threat T-01-06 accepted).

## Threat Flags

None new. The plan's threat register (T-01-04 config validation, T-01-05 repudiation/console report, T-01-06 settling DoS) is mitigated as designed: fail-fast ConfigError per key, console report as the Phase 1 audit surface, settling filter read-only in Phase 1. No new network endpoints, auth paths, or schema changes.

## Self-Check: PASSED

- All 9 claimed source files exist on disk (verified).
- All 4 task commits are ancestors of HEAD: 22e18d4, 92e6a10, 9e439a9, f5f8d98 (verified via git log af102c2..HEAD).
- Evidence artifacts delivered to main-tree phase dir: 01-02-realdata-run.txt, 01-02-pre-manifest.txt (6,183 lines), 01-02-post-manifest.txt (6,183 lines, diff EMPTY).
- Test suite: 59 passed. Real-data: 92 processed / 0 skipped / 0 errors. Zero-modification: manifest diff EMPTY.

---
*Phase: 01-foundation-grouping-seam*
*Completed: 2026-12-17*
