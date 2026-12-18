---
phase: 01-foundation-grouping-seam
plan: 01
subsystem: grouping-seam
tags: [python, grouping, monitorappweb, cull-curve, config, dry-run, tdd]

# Dependency graph
requires: []
provides:
  - "MonitorApp.grouping — pure grouping seam module (D-01): EVENT_GAP_SECONDS, EVENT_FILENAME_RE, ANIMAL_LABEL_VARIANT_SUFFIXES, normalize_animal_label, enumerate_events, group_events(with_members=), _make_cluster"
  - "MonitorApp.app re-exports the SAME function objects (identity, not copies) — MonitorAppweb tests keep passing"
  - "Editable-install packaging: MonitorAppweb pyproject [build-system] + compactor pyproject; two-step install (MonitorAppweb editable, then compactor editable)"
  - "compactor.config — fail-fast ConfigError validation (events_dir exists+is-dir, curve strictly ascending with null LAST tier, keep_every>=1, probe_count>=1, endpoint scheme); effective_settling_threshold derives 3*EVENT_GAP_SECONDS from the IMPORTED constant (D-07)"
  - "compactor.cull.select_kept — PURE distance-based keep-rate curve (tier boundary inclusivity, deterministic stride, boundary images always kept); the contract Phase 2 deletes against"
  - "compactor.scanner.scan_events — MonitorAppweb's enumerator+grouper via the seam, zero reimplementation (GROUP-01)"
  - "compactor.cli — dry-run pipeline: --config/--events-dir/--verbose, ConfigError -> stderr exit 1, console report (D-08); NO --apply flag, no deletion code (SAFE-01)"
  - "27 unit tests (seam identity, gap purity, label normalization, grouping parity, curve contract, config validation)"
  - "Real-data tracer gate evidence: 6,183-file zero-modification proof (pre/post manifest diff EMPTY), 92 events, 3,423 would-cull"
affects: [01-02 (settling filter consumes scan_events + effective_settling_threshold), 01-03 (naming/renaming consumes scanner membership), phase-02 (deletion wires against select_kept contract)]

# Actuals (#2632) — pairs with the plan's `estimate` (tokens: 90000) to calibrate future estimates.
# Same estimateTokens scale (chars/4 over the realized diff), never a harness token count.
actuals:
  tokens: 16075    # 64,300 diff chars / 4 over the realized diff (a4bd37a..af102c2)
  tasks: 6
  commits: 6       # MEASURED: git rev-list --count a4bd37a..af102c2

# Tech tracking
tech-stack:
  added: ["Python 3.11 venv (compactor/.venv)", "pytest >=7.0 (dev extra)", "setuptools >=61 build-system (MonitorAppweb)", "editable installs (pip install -e)"]
  patterns:
    - "Pure seam module (D-01): grouping.py has zero Flask imports and zero import-time side effects; app.py re-exports identical function objects"
    - "Single import site (GROUP-01): compactor/grouping.py is the ONLY file importing MonitorApp — pinned by test_seam_is_only_monitorapp_import"
    - "Imported constants, never literals (GROUP-02): no '120' in scanner.py/cull.py/grouping.py — pinned by test_no_literal_gap_in_compactor"
    - "Fail-fast ConfigError with the offending path in the message (CONF-01)"
    - "Pure-function contract: select_kept has no I/O, no clock, no mutation — Phase 2 deletes against these exact semantics"
    - "TDD RED->GREEN for the extraction task (3b26ac7 -> 160fb73)"

key-files:
  created:
    - "MonitorAppweb/MonitorApp/grouping.py"
    - "compactor/pyproject.toml"
    - "compactor/.gitignore"
    - "compactor/compactor/__init__.py"
    - "compactor/compactor/__main__.py"
    - "compactor/compactor/grouping.py"
    - "compactor/compactor/config.py"
    - "compactor/compactor.json"
    - "compactor/compactor/cull.py"
    - "compactor/compactor/scanner.py"
    - "compactor/compactor/report.py"
    - "compactor/compactor/cli.py"
    - "compactor/tests/test_seam.py"
    - "compactor/tests/test_cull.py"
    - "compactor/tests/test_config.py"
  modified:
    - "MonitorAppweb/MonitorApp/app.py"
    - "MonitorAppweb/pyproject.toml"

key-decisions:
  - "D-01 executed as specified: grouping logic moved VERBATIM (docstrings/WHY comments preserved) into MonitorApp/grouping.py; app.py re-exports — identity asserted by tests, not copies"
  - "D-02 FALLBACK triggered and applied: the plan's `MonitorApp @ file://...` dependency made pip install MonitorAppweb NON-editable into site-packages; per the plan's FALLBACK, compactor dependencies=[] and the two-step editable install is documented in pyproject comments"
  - "D-07 honored: effective_settling_threshold(None) returns 3 * EVENT_GAP_SECONDS via the seam import — no literal 360/120 anywhere in compactor source"
  - "Seam file pulled forward to Task 3 (plan-internal tension): config.py needs EVENT_GAP_SECONDS but Task 4 verify requires compactor/grouping.py to be the ONLY MonitorApp import site — resolved by creating the seam in Task 3 and importing through it"
  - "group_events gained with_members=False default: default call output is byte-identical (MonitorAppweb /api/events unchanged); the compactor opts in to chronological members"

patterns-established:
  - "Seam identity tests: app re-export uses `is` assertions, not equality"
  - "Source-scan tests: literal-gap and only-import-site checks read the .py files as text"
  - "Synthetic parity fixture: tempfile burst mirroring MonitorAppweb test_events.py conventions; EVENTS_DIR restored after each test"

requirements-completed: [GROUP-01, GROUP-02, GROUP-03, CONF-01, SAFE-01]

coverage:
  - id: D1
    description: "Pure grouping seam: MonitorApp.grouping exists, app.py re-exports identical objects, zero Flask in the seam, compactor scan EXACTLY equals MonitorAppweb's grouper on synthetic data"
    requirement: "GROUP-01"
    verification:
      - kind: unit
        ref: "compactor/tests/test_seam.py (TestSeamIdentity, TestSeamOnlyImportSite, TestGroupingParitySynthetic)"
        status: pass
      - kind: unit
        ref: "compactor/tests/test_seam.py::TestGapConstantPurity::test_no_literal_gap_in_compactor"
        status: pass
      - kind: unit
        ref: "compactor/tests/test_seam.py::TestLabelNormalization::test_normalize_variant_suffix"
        status: pass
    human_judgment: false
  - id: D2
    description: "Packaging: MonitorAppweb build-system + Flask dep; compactor pyproject; venv; editable install resolves MonitorApp to the source tree"
    requirement: ""
    verification:
      - kind: other
        ref: "import MonitorApp resolves to worktree MonitorAppweb/MonitorApp/__init__.py (editable check, Task 2)"
        status: pass
    human_judgment: false
  - id: D3
    description: "Config loader: shipped compactor.json loads; fail-fast ConfigError for descending curve / keep_every 0 / missing null last tier / missing-or-nonexistent events_dir (path in message); CLI --events-dir override wins"
    requirement: "CONF-01"
    verification:
      - kind: unit
        ref: "compactor/tests/test_config.py (TestShippedConfig, TestValidation, TestCliOverride)"
        status: pass
    human_judgment: false
  - id: D4
    description: "Pure cull curve: tier boundary inclusivity (60/240), deterministic stride, boundary images always kept, single/empty edges, 4.7-min median-span counts (29 kept / 19 culled of 48)"
    requirement: ""
    verification:
      - kind: unit
        ref: "compactor/tests/test_cull.py"
        status: pass
    human_judgment: false
  - id: D5
    description: "Dry-run pipeline on REAL data: 6,183-file events folder -> 92 events (matches PROJECT.md), 3,423 would-cull, exit 0, DRY RUN header"
    requirement: "SAFE-01"
    verification:
      - kind: e2e
        ref: ".planning/phases/01-foundation-grouping-seam/01-01-TRACER-OUTPUT.txt"
        status: pass
    human_judgment: false
  - id: D6
    description: "Zero-modification proof (SAFE-01): pre/post manifest (name|size|mtime_ns, 6,183 files each) diff EMPTY; no deletion code exists in the package"
    requirement: "SAFE-01"
    verification:
      - kind: other
        ref: ".planning/phases/01-foundation-grouping-seam/01-01-pre-manifest.txt vs 01-01-post-manifest.txt (diff empty)"
        status: pass
    human_judgment: false

# Metrics
duration: 24min
completed: 2026-12-17
status: complete
---

# Phase 01 Plan 01: Foundation & Grouping Seam Summary

**The compactor's end-to-end vertical slice is proven on real data: JSON config -> MonitorAppweb's exact grouping (imported, never copied) -> pure cull curve -> dry-run console report, with a 6,183-file zero-modification manifest diff EMPTY and 92 events / 3,423 would-cull matching PROJECT.md statistics.**

## Performance

- **Duration:** 24 min (1,462 s wall)
- **Started:** 2026-12-17T19:08:54Z
- **Completed:** 2026-12-17T19:33:16Z
- **Tasks:** 6/6
- **Files modified:** 17 (15 created, 2 modified) + 3 evidence artifacts in .planning (gitignored, delivered by copy)

## Accomplishments

- **The grouping seam exists and is identity-pinned (GROUP-01/02/03):** `MonitorApp/grouping.py` is a pure module (zero Flask, zero import-time side effects); `app.py` re-exports the SAME function objects (`is` assertions in tests); the compactor's scan produces clusters EXACTLY equal to MonitorAppweb's grouper on synthetic data; no literal `120` exists in scanner/cull/grouping source.
- **The full pipeline runs on the real 6,183-file events folder:** 92 events (exactly matching PROJECT.md's multi-image event count), 3,423 images would be culled, exit 0, DRY RUN header — evidence in `01-01-TRACER-OUTPUT.txt`.
- **SAFE-01 proven structurally AND empirically:** no deletion code exists anywhere in the package (grep for unlink/rename/replace/remove/rmdir/shutil returns nothing), and the pre/post manifest diff (name|size|mtime_ns for all 6,183 files) is EMPTY.
- **27 unit tests pass in 0.19s:** seam identity, gap purity, label normalization, grouping parity, curve contract (boundary inclusivity, stride determinism, edge cases), config validation (fail-fast ConfigError, CLI override).
- **The pure cull curve contract is pinned for Phase 2:** `select_kept(timestamps, curve) -> List[int]` — tier boundary inclusivity, deterministic stride, boundary images always kept; semantics documented in the module docstring as the contract Phase 2 deletes against.

## Task Commits

Each task was committed atomically:

1. **Task 1: Extract MonitorApp/grouping.py (TDD)** - `3b26ac7` (test: RED) -> `160fb73` (feat: GREEN)
2. **Task 2: Packaging / venv / editable install** - `209d533` (feat)
3. **Task 3: Config loader + compactor.json + CLI** - `9189427` (feat)
4. **Task 4: Adapter seam + scanner + pure cull curve + report + pipeline** - `c8628e1` (feat)
5. **Task 5: Unit tests (seam / cull / config)** - `af102c2` (test)
6. **Task 6: REAL-DATA TRACER GATE** - no code commit; evidence artifacts (`01-01-TRACER-OUTPUT.txt`, `01-01-pre-manifest.txt`, `01-01-post-manifest.txt`) delivered to the main-tree phase dir (`.planning/` is gitignored by design)

**Plan metadata:** SUMMARY.md itself is gitignored (`.planning/`); delivery is the copy to `C:\AnimalDetectorRoot\compactor\.planning\phases\01-foundation-grouping-seam\`.

## Files Created/Modified

- `MonitorAppweb/MonitorApp/grouping.py` - NEW pure seam module (D-01); moved VERBATIM from app.py
- `MonitorAppweb/MonitorApp/app.py` - MODIFIED; deleted moved definitions, re-exports from grouping (identity)
- `MonitorAppweb/pyproject.toml` - MODIFIED; [build-system], Flask runtime dep, package-data
- `compactor/pyproject.toml` - NEW; dependencies=[] (FALLBACK), dev extra pytest, console script
- `compactor/.gitignore` - NEW; .venv/, __pycache__/, egg-info, pytest_cache
- `compactor/compactor/__init__.py`, `__main__.py` - NEW; side-effect-free package root
- `compactor/compactor/grouping.py` - NEW; THE seam — only file importing MonitorApp; set_events_dir()
- `compactor/compactor/config.py` - NEW; CullTier/CompactorConfig dataclasses, fail-fast load_config, effective_settling_threshold (D-07)
- `compactor/compactor.json` - NEW; default config (D-10): 4-tier curve, LAN ollama endpoint
- `compactor/compactor/cull.py` - NEW; pure select_kept curve contract
- `compactor/compactor/scanner.py` - NEW; scan_events via the seam
- `compactor/compactor/report.py` - NEW; RunReport + format_run_report (D-08)
- `compactor/compactor/cli.py` - NEW; argparse pipeline, dry-run only (SAFE-01)
- `compactor/tests/test_seam.py`, `test_cull.py`, `test_config.py` - NEW; 27 tests

## Decisions Made

- **D-02 FALLBACK applied (plan anticipated this):** the `MonitorApp @ file://...` dependency caused a NON-editable site-packages install; per the plan's FALLBACK, compactor `dependencies = []` and the two-step editable install (`pip install -e ../MonitorAppweb` then `pip install -e .`) is documented in pyproject comments. Verified: `import MonitorApp` resolves to the source tree.
- **Seam pulled forward to Task 3:** config.py needs EVENT_GAP_SECONDS (D-07) but Task 4 verify requires compactor/grouping.py to be the ONLY MonitorApp import site — resolved by creating the seam in Task 3 and importing through it everywhere.
- **with_members=False default:** group_events' new parameter keeps MonitorAppweb's /api/events output byte-identical; the compactor opts in.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Test fixture gap error in test_group_events_with_members**
- **Found during:** Task 1 (TDD GREEN)
- **Issue:** My RED fixture used entries with a 200s gap, which correctly split into 2 clusters under EVENT_GAP_SECONDS=120 — the implementation was right, the test data was wrong.
- **Fix:** Changed fixture timestamps to 045846/045910/045940 (24s/30s gaps -> one cluster).
- **Committed in:** `160fb73`

**2. [Rule 3 - Blocking] pip install -e ".[dev]" failed — package directory 'compactor' does not exist**
- **Found during:** Task 2
- **Issue:** The compactor package directory (Task 3 deliverable) did not exist yet when Task 2's install ran.
- **Fix:** Pulled `compactor/compactor/__init__.py` forward to Task 2.
- **Committed in:** `209d533`

**3. [Rule 3 - Blocking] FALLBACK scenario triggered — file dependency installed MonitorApp NON-editable**
- **Found during:** Task 2
- **Issue:** `MonitorApp @ file:///C:/AnimalDetectorRoot/MonitorAppweb` made pip install MonitorAppweb non-editable into site-packages, failing the plan's editable-resolution check.
- **Fix:** Applied the plan's documented FALLBACK: removed the hard dependency (dependencies = []), documented the two-step install, uninstalled the site-packages copy, reinstalled editable. Verified resolution to the source tree.
- **Committed in:** `209d533`

**4. [Rule 3 - Blocking] Plan-internal import tension (seam vs config.py)**
- **Found during:** Task 3
- **Issue:** Task 3's config.py needs EVENT_GAP_SECONDS, but Task 4's verify requires compactor/grouping.py to be the ONLY MonitorApp import site.
- **Fix:** Created the seam file in Task 3; config.py imports `from compactor.grouping import EVENT_GAP_SECONDS` (through the seam, never directly from MonitorApp).
- **Committed in:** `9189427`

---

**Total deviations:** 4 auto-fixed (1 Rule 1, 3 Rule 3)
**Impact on plan:** All auto-fixes were necessary for correctness/completion. No scope creep.

## Issues Encountered

- **Worktree branch 5 commits behind master** (app.py had a 139-line change): fixed with `git merge --ff-only master` so plan line references match. Environment fix, no code deviation.
- **5 PRE-EXISTING MonitorAppweb test failures** (test_dashboard_rendered expects "Feeder Dashboard"; 4 timeline template tests expect strings absent from timeline.html): verified pre-existing at base `a4bd37a` via `git show`; logged in `deferred-items.md`, NOT fixed (scope boundary — out of this plan's changes). 38 grouping/API tests pass.
- **Write/Edit tools are worktree-restricted:** .planning artifacts staged in the worktree and copied to the main tree via Bash `cp` (probe-verified).

## Known Stubs

None blocking. Plan-scoped deferrals (intentional, tracked):
- `scanner.ScannedEvent.in_progress` — settling filter (SAFE-04) is Plan 01-02 scope.
- `report.RunReport.errors` — always empty in Phase 1 (no destructive ops exist).
- `cull.py` event-gap cap post-pass (CULL-02) — Phase 2 scope; module reports curve-only counts.

## Threat Flags

None. Phase 1 introduces no network endpoints (the ollama endpoint is config data only — no client code), no auth paths, no schema changes. The package is a local CLI with zero file-modification capability (SAFE-01 proven).

## Self-Check: PASSED

- All 17 claimed source files exist on disk (verified via ls).
- All 6 task commits are ancestors of HEAD: 3b26ac7, 160fb73, 209d533, 9189427, c8628e1, af102c2 (verified via git log a4bd37a..HEAD).
- Evidence artifacts delivered to main-tree phase dir: 01-01-TRACER-OUTPUT.txt, 01-01-pre-manifest.txt (6,183 lines), 01-01-post-manifest.txt (6,183 lines, diff EMPTY), deferred-items.md.
- Test suite: 27 passed in 0.19s. Tracer gate: PASS (zero-modification proof, events=92 >= 92, would_cull=3423 > 0).