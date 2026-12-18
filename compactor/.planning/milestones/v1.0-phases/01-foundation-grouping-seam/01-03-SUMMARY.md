---
phase: 01-foundation-grouping-seam
plan: 03
subsystem: parity-proof-and-hardening
tags: [python, parity, safe-01, group-01, group-02, group-03, d-05, cli-hardening, exit-codes]

# Dependency graph
requires:
  - phase: 01-01
    provides: "MonitorApp.grouping seam (EVENT_GAP_SECONDS, enumerate_events, group_events with_members), compactor.grouping adapter, compactor.scanner.scan_events"
  - phase: 01-02
    provides: "settling filter (SAFE-04), structured console report (SAFE-02), config validation surface (CONF-02/03), CLI pipeline with per-event error isolation"
provides:
  - "D-05: MonitorAppweb EVENTS_DIR aligned to C:\\AnimalDetectorRoot\\events — the web timeline and the compactor read the SAME folder on this machine"
  - "tests/test_parity.py — parity proven THREE ways: structural identity (same function objects), synthetic exact match, real-data comparison against the web app's own /api/events (the web app is the ORACLE)"
  - "tests/test_no_modification.py — SAFE-01 zero-modification regression lock (manifest diff EMPTY after full CLI dry-run)"
  - "tests/test_cli_errors.py + hardened cli.py/config.py — exit-code contract 0 success / 1 config-usage / 2 unexpected; no Python traceback for expected failures"
affects: [phase-02 (deletion behind --apply must consciously update test_no_modification.py), phase-03 (web display of renamed events consumes the proven seam)]

# Actuals (#2632) — pairs with the plan's `estimate` (tokens: 55000) to calibrate future estimates.
# Same estimateTokens scale (chars/4 over the realized diff), never a harness token count.
actuals:
  tokens: 6812     # 27,248 diff chars / 4 over the realized diff (f5f8d98..HEAD)
  tasks: 4
  commits: 4        # MEASURED: git rev-list --count f5f8d98..HEAD

# Tech tracking
tech-stack:
  added: []   # No new libraries — pytest 9.2.0 + Python 3.11.15 venv from Plan 01-01
  patterns:
    - "Parity proven three ways: structural identity (function-object identity across app.py / grouping.py / compactor seam), synthetic exact cluster match, real-data comparison against /api/events"
    - "Subprocess-based CLI tests: real exit codes + real stderr streams, hermetic via PYTHONPATH pointing at the worktree's MonitorAppweb source tree"
    - "Error contract: 0 success / 1 config-usage / 2 unexpected — expected failures never produce a traceback"

key-files:
  created:
    - "compactor/tests/test_parity.py"
    - "compactor/tests/test_no_modification.py"
    - "compactor/tests/test_cli_errors.py"
  modified:
    - "MonitorAppweb/MonitorApp/config.py"
    - "compactor/compactor/cli.py"
    - "compactor/compactor/config.py"

key-decisions:
  - "D-05 executed: MonitorAppweb EVENTS_DIR hardcoded to C:\\AnimalDetectorRoot\\events (accepted C3 drift trade-off, documented in 01-CONTEXT.md)"
  - "Usage errors exit 1 (not argparse's default 2) via _CleanArgumentParser — the plan's contract is 0 success / 1 config-usage / 2 unexpected"
  - "Subprocess CLI tests set PYTHONPATH to the worktree's MonitorAppweb — hermetic: tests exercise the code under development, not the editable install's copy"
  - "Real-data parity asserts sum(event_count) == EVENT_FILENAME_RE file count (92 clusters / 6,183 images) — every image belongs to exactly one cluster, no fragmentation, no loss"

requirements-completed: [GROUP-01, GROUP-02, GROUP-03]

coverage:
  - id: D1
    description: "Parity three ways: structural identity (app.group_events IS grouping.group_events IS compactor.grouping.group_events), synthetic exact cluster match on a variant-label burst, real-data comparison vs /api/events (92 compactor clusters >= 50 API cap; API set subset of compactor set)"
    requirement: "GROUP-01, GROUP-02, GROUP-03"
    verification:
      - kind: unit
        ref: "compactor/tests/test_parity.py (TestStructuralIdentity, TestSyntheticParity, TestRealDataParity)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Zero-modification guarantee: full CLI dry-run subprocess leaves the events dir byte-identical (name/size/mtime_ns manifest diff EMPTY), including non-event files; permanent regression lock for Phase 2"
    requirement: "SAFE-01"
    verification:
      - kind: e2e
        ref: "compactor/tests/test_no_modification.py (TestZeroModification)"
        status: pass
    human_judgment: false
  - id: D3
    description: "CLI error contract: missing config / malformed JSON / binary config / nonexistent events_dir -> exit 1 with clean 'compactor: config error:' stderr, no traceback; usage error -> exit 1; valid run -> exit 0"
    requirement: ""
    verification:
      - kind: e2e
        ref: "compactor/tests/test_cli_errors.py (TestCliErrorContract) + manual gate (EXIT=1, no Traceback)"
        status: pass
    human_judgment: false
  - id: D4
    description: "D-05 alignment: MonitorAppweb config.EVENTS_DIR == C:\\AnimalDetectorRoot\\events; MonitorAppweb suite failure set UNCHANGED from base (38 pass / 5 pre-existing stale-template fails)"
    requirement: ""
    verification:
      - kind: unit
        ref: "MonitorAppweb/MonitorApp/config.py + pytest MonitorAppweb/tests (38/5, identical set to base)"
        status: pass
    human_judgment: false

# Metrics
duration: 9min
completed: 2026-12-17
status: complete
---

# Phase 01 Plan 03: Foundation & Grouping Seam — Parity Proof & Hardening Summary

**Success criterion 2 is now verified evidence, not a claim: the compactor's grouping produces identical clusters to MonitorAppweb's timeline — proven structurally (same function objects), synthetically (exact cluster match), and on the real 6,183-file corpus (92 clusters, sum of event_count == file count, /api/events output a strict subset) — with the zero-modification guarantee locked as a permanent regression test and the CLI hardened to a clean 0/1/2 exit-code contract.**

## Performance

- **Duration:** ~9 min (20:35:28Z -> 20:44Z wall)
- **Started:** 2026-12-17T20:35:28Z
- **Completed:** 2026-12-17T20:44Z
- **Tasks:** 4/4
- **Files modified:** 6 (3 created, 3 modified)

## Accomplishments

- **D-05 executed:** MonitorAppweb `config.py` EVENTS_DIR aligned to `C:\AnimalDetectorRoot\events` — the web timeline and the compactor now read the SAME folder on this machine, which is what makes the real-data parity comparison meaningful. The legacy `C:\altcode\AnimalDetector\events` folder (3,391 files, old naming) is now UNUSED by the web app on this machine (D-04); `E:\events` remains the saved copy for refreshing the test folder.
- **Parity proven three ways (success criterion 2):**
  - STRUCTURAL: `MonitorApp.app.group_events IS MonitorApp.grouping.group_events IS compactor.grouping.group_events` (and likewise enumerate_events / normalize_animal_label / EVENT_GAP_SECONDS / EVENT_FILENAME_RE) — parity by construction, proven by identity.
  - SYNTHETIC: compactor `scan_events` output EXACTLY equals MonitorAppweb `group_events` output (same count, same order, same start_ts/end_ts/animal/event_count) on a burst including an `opossum_consensus` variant file — GROUP-03 chaining verified (variant chains with base label -> 4-member opossum cluster).
  - REAL-DATA (the headline proof): **92 clusters, 6,183 images; sum of cluster event_count == EVENT_FILENAME_RE file count (6,183)** — every image belongs to exactly one cluster, no fragmentation, no loss. The web app's own `/api/events` output (50-entry cap) is a strict subset of the compactor's cluster set (92 >= 50).
- **SAFE-01 locked as a regression test:** full CLI dry-run as a real subprocess leaves the events dir byte-identical (name/size/mtime_ns manifest diff EMPTY), including non-event files (notes.txt, arm-log txt). Phase 2 (deletion behind --apply) must consciously update this test.
- **CLI hardened to a clean error contract:** ConfigError -> `compactor: config error: <msg>` stderr, exit 1 (now also for the `--events-dir` override and binary/non-UTF8 config files, which previously escaped as tracebacks); unexpected scan exceptions -> `compactor: unexpected error: <type>: <msg>`, exit 2; usage errors -> exit 1; success -> exit 0. `logging.basicConfig(DEBUG if --verbose else INFO)` verified present from Plan 01-01.
- **Full suite green:** 72 compactor tests pass (59 baseline + 13 new: 5 parity, 2 no-modification, 6 CLI-errors). MonitorAppweb failure set UNCHANGED from base (38 pass / 5 pre-existing stale-template fails per deferred-items.md).

## Task Commits

Each task was committed atomically:

1. **Task 1: Align MonitorAppweb EVENTS_DIR (D-05)** - `2c829c1` (feat)
2. **Task 2: Parity test suite (structural, synthetic, real-data)** - `1fd5d97` (test)
3. **Task 3: Zero-modification guarantee (SAFE-01 regression lock)** - `3e81b43` (test)
4. **Task 4: CLI hardening (exit codes, clean failures)** - `f65aed2` (feat)

**Plan metadata:** SUMMARY.md itself is gitignored (`.planning/`); delivery is the copy to `C:\AnimalDetectorRoot\compactor\.planning\phases\01-foundation-grouping-seam\`.

## TDD Gate Compliance

Task 2 carried `tdd="true"`. **The RED-GREEN cycle collapsed to GREEN-on-first-run — by design, not by violation.** The parity tests are VERIFICATION tests for behavior that already exists by construction (the Plan 01-01 seam guarantees `app.group_events IS grouping.group_events IS compactor.grouping.group_events`). Per the TDD fail-fast rule 1 ("unexpected GREEN in RED phase: investigate before proceeding"), the investigation confirmed: the feature exists by construction — that IS the phase's headline claim (success criterion 2). There was no implementation gap to drive a RED phase, so no `feat(01-03)` implementation commit was required for Task 2; the `test(01-03)` commit `1fd5d97` contains the full parity suite, which passed on first run (5/5, real-data layer RUN not skipped). The plan's own Task 4 (CLI hardening) produced the `feat(01-03)` commit `f65aed2`.

## Files Created/Modified

- `MonitorAppweb/MonitorApp/config.py` - MODIFIED; EVENTS_DIR aligned to `C:\AnimalDetectorRoot\events` (D-05)
- `compactor/tests/test_parity.py` - NEW; 5 tests (structural identity x2, synthetic exact match, real-data x2)
- `compactor/tests/test_no_modification.py` - NEW; 2 tests (SAFE-01 manifest-identity lock, no-stray-files lock)
- `compactor/tests/test_cli_errors.py` - NEW; 6 tests (exit-code contract 0/1/2)
- `compactor/compactor/cli.py` - MODIFIED; error contract (exit 0/1/2), `_CleanArgumentParser` (usage -> 1), `--events-dir` override wrapped, scan wrapped -> exit 2
- `compactor/compactor/config.py` - MODIFIED; UnicodeDecodeError (binary/non-UTF8 config) -> clean ConfigError

## Decisions Made

- **D-05 executed as decided:** hardcode `C:\AnimalDetectorRoot\events` in MonitorAppweb config.py (accepted C3 drift trade-off if the tree moves).
- **Usage errors exit 1** (not argparse's default 2) via `_CleanArgumentParser.error()` override — the plan's acceptance criteria states "Exit codes: 0 success, 1 config/usage, 2 unexpected".
- **`--events-dir` override wrapped:** a nonexistent override path previously escaped as a raw ConfigError traceback; now clean exit 1 per the plan's contract ("nonexistent events_dir -> exit 1").
- **Subprocess CLI tests are hermetic:** PYTHONPATH points at the worktree's MonitorAppweb source tree so the tests exercise the code under development, not the editable install's copy.
- **Real-data parity is the oracle direction:** the web app's `/api/events` is the ORACLE; the compactor's cluster set must be a superset (the API's 50-entry cap can only truncate).

## Deviations from Plan

### Auto-fixed Issues

None — no Rule 1/2/3 deviations were required. All plan tasks executed as written; the two plan-vs-reality adjustments below are documented conditions, not auto-fixes.

### Plan-vs-reality adjustments (documented conditions)

**1. Task 1 verify gate "MonitorAppweb suite exits 0" cannot pass at base**
- **Condition:** 5 PRE-EXISTING stale-template test failures (documented in deferred-items.md since Plan 01-01; failure set verified IDENTICAL to base: 38 pass / 5 fail before and after the config change).
- **Handling:** followed the 01-01 precedent — verified the failure set is UNCHANGED (no regression from the D-05 change; the suite monkeypatches EVENTS_DIR per-test, so it is path-independent).

**2. Task 2 TDD cycle collapsed (see TDD Gate Compliance)**
- **Condition:** parity holds by construction; the tests passed on first run.
- **Handling:** investigated per fail-fast rule 1, confirmed the feature exists by construction, documented the collapse. No fabricated RED evidence.

## Issues Encountered

- **Worktree branch was at a stale base:** the agent worktree branch `worktree-agent-aac9802ea2e8a7d61` sat at 15397a5 (the public-repo base) while master was at f5f8d98 (Plans 01-01/01-02). The branch had ZERO unique commits (merge-base == HEAD), so it was fast-forwarded to master at startup (`git merge --ff-only master`) — a pure fast-forward, no work lost. All plan work then proceeded on the aligned tree.
- **The real events folder is LIVE:** the detector wrote files today (newest 2026-12-17 06:53). The real-data parity tests scan it twice (compactor side + API side); if the detector writes between the scan and the file count, the `sum(event_count) == file_count` assertion could flake by +/-1. Mitigation: re-run on flake. Not observed during this execution (92 clusters / 6,183 images, stable).
- **gsd_run CLI unavailable in this environment:** state/requirements marking (`state.advance-plan`, `requirements.mark-complete`, `roadmap.update-plan-progress`) was NOT performed — per the dispatch objective, the orchestrator owns STATE.md/ROADMAP.md writes after the wave completes.

## Known Stubs

None blocking. Plan-scoped deferrals from earlier plans still apply (intentional, tracked):
- `report.RunReport.errors` — always empty in Phase 1 (no destructive ops exist); populated by the per-event error isolation path when Phase 2 adds deletion.
- Settling filter affects REPORTING only in Phase 1; becomes the Phase 2 race guard — semantics pinned by 01-02.

## Threat Flags

None new. The plan's threat register dispositions held: T-01-07 (D-05 hardcode) accepted as the user decision; T-01-08 (error messages name paths/keys) accepted for a local single-user tool; T-01-09 (repudiation/parity evidence) MITIGATED — the real-data parity test prints cluster counts (92 clusters / 6,183 images), recorded here and in the test output. No new network endpoints, auth paths, or schema changes.

## Self-Check: PASSED

- All 6 claimed source files exist on disk (verified via ls).
- All 4 task commits are ancestors of HEAD: 2c829c1, 1fd5d97, 3e81b43, f65aed2 (verified via git merge-base --is-ancestor).
- Commits measured from the plan-head ledger: `git rev-list --count f5f8d98..HEAD` = 4 (matches frontmatter `commits: 4`).
- Test suites: compactor 72 passed (59 baseline + 13 new); MonitorAppweb 38 passed / 5 failed — failure set IDENTICAL to base (pre-existing stale-template tests per deferred-items.md).
- Real-data parity: 92 clusters / 6,183 images; sum(event_count) == EVENT_FILENAME_RE file count; /api/events subset verified. Zero-modification: manifest diff EMPTY.

---
*Phase: 01-foundation-grouping-seam*
*Completed: 2026-12-17*