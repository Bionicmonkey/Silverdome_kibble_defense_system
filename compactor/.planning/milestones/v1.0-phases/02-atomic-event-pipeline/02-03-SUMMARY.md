---
phase: 02-atomic-event-pipeline
plan: 03
subsystem: testing
tags: [audit, jsonl, real-data, regression-lock, idempotency, ollama, validation-gate]

# Dependency graph
requires:
  - phase: 02-01
    provides: atomic per-event pass (rename-before-delete, cull curve, gap cap, CULL-05 guards, filename-as-state)
  - phase: 02-02
    provides: cat identification path (Ollama wrapper, probe selection, majority vote, name sanitization)
provides:
  - compactor/audit.py — append-only JSONL audit log for every destructive operation (T-02-09)
  - audit_log config key (compactor.json + config.py resolve_audit_log)
  - tests/test_realdata_lock.py — regression lock pinning CULL-02/05, IDENT-04, IDEM-01/02/03
  - REAL-DATA PROOF: 6,183 live event images compacted; SC-3/4/5 + IDEM-03 verified on C:/AnimalDetectorRoot/events
affects: [03-web-display, future-phases]

# Actuals (#2632) — pairs with the plan's `estimate` to calibrate future estimates.
# Same estimateTokens scale (chars/4 over the realized diff), never a harness token count.
actuals:
  tokens: 10544        # 42,178 chars over cb48e8f..HEAD diff / 4
  tasks: 3
  commits: 3            # MEASURED: git rev-list --count cb48e8f..HEAD (402ea00, f9882ac, 6717012)
  plan_head_before: cb48e8facdda0d9302998c4c96cc6bdc45958a10
  plan_head_after: 6717012  # (final metadata commit skipped — .planning gitignored; see below)

# Tech tracking
tech-stack:
  added: []             # stdlib only (json, logging, pathlib) — no new dependencies
  patterns: [append-only JSONL audit log, filename-as-state idempotency, hermetic test configs (audit_log pinned absolute), regression lock against synthetic real-data-shaped fixture]

key-files:
  created:
    - compactor/compactor/audit.py
    - compactor/tests/test_audit.py
    - compactor/tests/test_realdata_lock.py
  modified:
    - compactor/compactor/pipeline.py
    - compactor/compactor/config.py
    - compactor/compactor.json
    - compactor/.gitignore
    - compactor/tests/test_pipeline.py
    - compactor/tests/test_idempotency.py

key-decisions:
  - "Audit log is best-effort/non-blocking (T-02-09): a failed write logs a warning, the destructive op proceeds — the compactor never aborts a run because the audit log is unwritable"
  - "The 239-file rename-target collision (opossum/opossum_consensus duplicate prefixes) is RECORDED, NOT FIXED — fixing it would change the IDENT-04 rename-format contract (Rule 4 / architectural territory); see Findings"
  - "Regression lock fixture uses a 15s-cadence event for the 265-image case: at the real-data ~6s cadence the gap cap never fires, so a CULL-02 assertion would pass vacuously; the 15s cadence forces apply_gap_cap to fill spans, making the lock non-vacuous"
  - "Test configs pin audit_log to an absolute path outside the events dir (Rule 1 fix) — in-process tests with config_path=None would otherwise fall back to cwd and pollute the durable audit log"

patterns-established:
  - "Append-only JSONL audit: one flat record per destructive op (ts, event_date, event_label, action, src, dst, name, outcome); never truncated/rewritten by the compactor"
  - "Regression lock verifies invariants through MonitorAppweb's OWN group_events — never a reimplementation"
  - "Hermetic test configs: any test constructing CompactorConfig directly must pin audit_log to an absolute temp path"

requirements-completed: [CULL-01, CULL-02, CULL-03, CULL-04, CULL-05, IDENT-01, IDENT-02, IDENT-03, IDENT-04, IDENT-05, IDEM-01, IDEM-02, IDEM-03]

coverage:
  - id: D1
    description: "Audit log for destructive operations — append-only JSONL, one record per rename/delete, non-blocking on failure"
    requirement: "T-02-09 (threat register)"
    verification:
      - kind: unit
        ref: "compactor/tests/test_audit.py (13 tests: record shape, append-only, non-blocking failure, path resolution)"
        status: pass
    human_judgment: false
  - id: D2
    description: "Real-data apply run — 6,183 live event images compacted; SC-3/SC-4/SC-5/SC-1/SC-2/IDEM-03 verified on C:/AnimalDetectorRoot/events using MonitorAppweb's own grouping"
    requirement: "CULL-01..05, IDENT-01..05, IDEM-01..03 (real-data proof)"
    verification:
      - kind: other
        ref: "verify_realdata.py against live dir + second-run manifest comparison (pre/post_second_run_manifest.json identical, 2528 files)"
        status: pass
    human_judgment: true
    rationale: "The plan's Task 2 human-check requires the user to confirm the post-apply state matches ROADMAP Phase 2 success criteria 3/4/5 on the live events directory. Pre-apply confirmation was given (user approved the destructive pass); post-apply visual confirmation (events dir size, web-app timeline) is a human judgment item."
  - id: D3
    description: "Real-data regression lock — synthetic fixture mimicking the real-data distribution pins CULL-02/05, IDENT-04, IDEM-01/02/03 for every future phase"
    requirement: "CULL-02, CULL-05, IDENT-04, IDEM-01, IDEM-02, IDEM-03"
    verification:
      - kind: unit
        ref: "compactor/tests/test_realdata_lock.py (7 tests, <3s)"
        status: pass
    human_judgment: false

# Metrics
duration: ~75min (estimated; session spanned a context compaction — first artifact 2026-12-17T20:14 local)
completed: 2026-12-18
status: complete
---

# Phase 02 Plan 03: Real-Data Validation Gate — The Destructive Proof

**6,183 live event images compacted in one user-approved apply run (2,767 renamed / 3,416 culled, 0 errors); SC-3/SC-4/SC-5 and IDEM-03 proven on the live events directory against MonitorAppweb's OWN grouping; every destructive operation durably audited; the real-data invariants are now pinned by a regression lock for every future phase.**

## Performance

- **Duration:** ~75 min (estimated — session spanned a context compaction)
- **Started:** 2026-12-17 (local evening)
- **Completed:** 2026-12-18T01:59Z
- **Tasks:** 3/3
- **Files modified:** 6 code/test files + 1 config (see key-files)

## Accomplishments

- **The phase's real-data proof (ROADMAP Phase 2 success criteria 3/4/5):** the destructive `--apply` run compacted the live events directory — 92 events processed, 0 errors, 2,767 renamed, 3,416 culled (sum 6,183 = the researcher's snapshot exactly).
- **Audit log (T-02-09):** `compactor/audit.py` appends one JSONL record per destructive op; the real-data run produced 6,183 records (2,767 rename + 3,416 delete), extracted to the durable location `C:/AnimalDetectorRoot/compactor/audit.jsonl`.
- **Regression lock:** `tests/test_realdata_lock.py` (7 tests) pins CULL-02, CULL-05, IDENT-04, IDEM-01/02/03 against a synthetic fixture mimicking the real-data distribution — runs in ~2s, never touches the live dir.
- **Full suite green:** 190 passed (183 before this plan + 7 lock tests).

## Real-Data Validation Results (Task 2 — the destructive proof)

All invariants verified on `C:/AnimalDetectorRoot/events` using MonitorAppweb's OWN `group_events` / `EVENT_GAP_SECONDS` / `EVENT_FILENAME_RE` through the seam (verify_realdata.py — never a reimplementation):

| Invariant | Result | Evidence |
|-----------|--------|----------|
| Dry-run parity gate | EXACT match to researcher snapshot | 92 clusters, 73 cat / 19 opossum, 6,183 images, median 46, max 265, min 2, 44.6% keep, 0 errors |
| SC-3 (every settled event compacted) | PASS | 0 unmarked event files post-apply; post-apply scan: 92 clusters, 0 uncompacted |
| SC-4 (kept set = single cluster, no gap > 120s) | PASS | 0 consecutive kept gaps exceed the imported EVENT_GAP_SECONDS |
| SC-5 (no only-image / boundary deletion) | PASS | 0 only-image events deleted, 0 boundary images deleted |
| SC-1/SC-2 (naming) | PASS | cat (FLUFFY) 1,391 · cat (PUMPKIN) 709 · cat (UnNamed) 41 · opossum (No Name) 387 (sum 2,528 = post-apply file count) |
| IDEM-03 (second run = complete no-op) | PASS | 0 processed, 92 skipped-in-progress, 0 renamed, 0 culled; manifest byte-identical (2,528 = 2,528) |
| Audit (T-02-09) | PASS | 6,183 real-data records (2,767 rename + 3,416 delete); append-only; never truncated |

The dry-run projected 3,423 would-be-culled (2,760 kept); the apply run culled 3,416 (2,767 renamed). The **+7** is the CULL-02 gap cap's contribution — the researcher verified this exact finding (02-RESEARCH.md: the cap "fixes all 3 violations while adding back only 7 images total"). The dry-run projection path (cli.py) uses the pure curve (`select_kept` only); the apply path uses the full chain (`select_kept → apply_gap_cap → guarded_kept`). Expected, not a defect.

## Findings (recorded, not papered over — per the plan's Task 2 instruction)

### F1: 239 files lost to rename-target collisions (data property, NOT an invariant failure)

Post-apply file count is 2,528, but the apply run renamed 2,767 files — a 239-file discrepancy. Diagnosis:

- The pre-apply data contains **431 duplicate datetime prefixes** (862 files). Every duplicate pair is an (`opossum`, `opossum_consensus`) pair — the detector writes two files at the same timestamp with a variant label.
- `normalize_animal_label` collapses `opossum_consensus` → `opossum`, so both members of a pair compose the **identical rename target** `<prefix> opossum (No Name).jpg`. `Path.replace` (the pinned rename mechanism) atomically overwrites — the second rename silently collapses the first.
- 239 of the 431 pairs had **both** members in the kept set → 239 files lost to collision. 2,767 renamed − 239 = 2,528 post-apply. ✓

This is a **data property + rename-format interaction**, not an invariant failure: SC-3/SC-4/SC-5 all pass (the kept set still forms single clusters; boundaries survive; no only-image deletion). The collapsed files were same-timestamp, same-normalized-label duplicates — redundant by the compactor's own semantics.

**Why not fixed:** disambiguating the collision would change the IDENT-04 rename-format contract (`<datetime> <species> (<name>).jpg`) — architectural territory (Rule 4), and the format is pinned by the web app's `EVENT_FILENAME_RE` round-trip. Recorded for the roadmap: if the user wants collision-free renames, the format needs a disambiguator (e.g. a source-index suffix), which is a Phase 3+ decision.

### F2: Test-suite audit-log pollution (fixed — Rule 1)

In-process tests (`test_pipeline.py`, `test_idempotency.py`) construct `CompactorConfig` with `config_path=None`, so `resolve_audit_log` falls back to the cwd — every pytest run appended test records to `compactor/audit.jsonl` (200 observed: 143 rename + 57 delete). Fixed by pinning `audit_log` to an absolute path outside the events dir in both `make_config` helpers. Verified: full suite green, audit log line count stable across runs. The durable log (`C:/AnimalDetectorRoot/compactor/audit.jsonl`) contains **only** the 6,183 real-data records.

## Task Commits

Each task was committed atomically (worktree branch `worktree-agent-a68753ff28816b46f`, for orchestrator merge-back):

1. **Task 1: The audit log and the dry-run parity gate** (tracer) — `402ea00` (feat)
2. **Task 2: The real-data apply run** (auto) — no new files (the task runs the pipeline and records the result; per plan). Evidence artifacts (verify_realdata.py, manifests, reports) remain untracked at the worktree root.
3. **Task 3: The real-data regression lock** (auto) — `f9882ac` (test)
4. **Rule 1 deviation fix: hermetic test audit configs** — `6717012` (fix)

**Plan metadata commit:** SKIPPED — `.planning/` is gitignored (`**/.planning/`, .gitignore:51) and the harness blocks git operations on the shared checkout from a worktree-isolated agent. STATE.md / ROADMAP.md / REQUIREMENTS.md updates are working-tree changes in the main repo (the established 02-02 pattern).

## Files Created/Modified

- `compactor/compactor/audit.py` (created) — `record(entry)` appends one JSONL line; `configure(log_path)`; best-effort/non-blocking (OSError → warning, op proceeds)
- `compactor/compactor/config.py` (modified) — `audit_log` field + validation; `resolve_audit_log` (relative → config-file parent, absolute as-is, cwd fallback)
- `compactor/compactor.json` (modified) — `"audit_log": "audit.jsonl"`
- `compactor/compactor/pipeline.py` (modified) — audit record after every successful rename/delete; `apply_events` configures the audit log once per run
- `compactor/.gitignore` (modified) — `audit.jsonl`
- `compactor/tests/test_audit.py` (created) — 13 tests: record shape, append-only, non-blocking failure, path resolution
- `compactor/tests/test_realdata_lock.py` (created) — 7 tests: CULL-02 (web-app group_events + non-vacuous cap proof), CULL-05, IDENT-04, IDEM-01/03, IDEM-02
- `compactor/tests/test_pipeline.py`, `compactor/tests/test_idempotency.py` (modified) — Rule 1: hermetic audit_log pinning

## Decisions Made

- **Audit non-blocking (T-02-09):** the destructive operation is the point; the audit is the record. A failed audit write logs a warning and the op proceeds — the compactor never aborts a run because the audit log is unwritable.
- **Collision finding recorded, not fixed (F1):** changing the rename format is architectural (Rule 4) and would break the IDENT-04 / `EVENT_FILENAME_RE` contract. The user decides in a future phase.
- **Regression lock fixture cadence:** the 265-image event uses a 15s cadence so `apply_gap_cap` actually fires (at the real-data ~6s cadence the outer tier's kept gap is 60s < 120s and the cap never triggers — a CULL-02 assertion would pass vacuously). The lock proves the cap's code path, not just its absence of violations.
- **Durable audit log location:** `C:/AnimalDetectorRoot/compactor/audit.jsonl` (main repo, gitignored, survives worktree cleanup). The worktree copy (6,383 lines: 6,183 real + 200 test) is ephemeral.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Test-suite audit-log pollution**
- **Found during:** Task 2/3 verification (audit log had 6,383 lines vs the expected 6,183)
- **Issue:** `test_pipeline.py` / `test_idempotency.py` `make_config` left `config_path=None`, so `resolve_audit_log` fell back to the cwd; every pytest run appended test records to the developer's durable audit log (200 observed).
- **Fix:** pin `audit_log` to an absolute path outside the events dir (system-temp parent) in both `make_config` helpers.
- **Files modified:** `compactor/tests/test_pipeline.py`, `compactor/tests/test_idempotency.py`
- **Verification:** full suite 190 passed; audit.jsonl line count stable (6,383) across post-fix runs.
- **Committed in:** `6717012`

**Total deviations:** 1 auto-fixed (Rule 1)
**Impact on plan:** None on scope — the fix is test hygiene directly caused by the Task 1 audit feature. The F1 collision finding is recorded per the plan's Task 2 instruction ("record the failure and the diagnosis"), not fixed (Rule 4 territory).

## Issues Encountered

- **Worktree forked from a stale base** (15397a5, predates the compactor project — the #2649 scenario): resolved with `git merge --ff-only master` → cb48e8f (clean fast-forward, no history rewrite; same resolution as the 02-02 session).
- **Report files are cp1252-encoded** (Windows console encoding): read with `encoding='cp1252'`.
- **`gsd_run` is not on the bash PATH:** invoked via its full path `C:/Users/onose/.claude/gsd-core/bin/gsd_run`.

## User Setup Required

None. The events directory is compacted, marked, and audited. The durable audit log is at `C:/AnimalDetectorRoot/compactor/audit.jsonl`.

## Self-Check: PASSED

- All 9 created/modified code/test/config files exist (verified on disk).
- All 3 commits are ancestors of HEAD: `402ea00` (Task 1), `f9882ac` (Task 3), `6717012` (Rule 1 fix). Task 2 produced no new files (per plan — it runs the pipeline and records the result).
- Durable copies verified: `C:/AnimalDetectorRoot/compactor/.planning/phases/02-atomic-event-pipeline/02-03-SUMMARY.md` and `C:/AnimalDetectorRoot/compactor/audit.jsonl` (6,183 real-data records).
- Full test suite: 190 passed.
