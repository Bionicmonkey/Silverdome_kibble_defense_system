---
phase: 02-atomic-event-pipeline
reviewed: 2026-12-17T12:00:00Z
depth: standard
files_reviewed: 21
files_reviewed_list:
  - compactor/audit.py
  - compactor/cli.py
  - compactor/config.py
  - compactor/cull.py
  - compactor/identify.py
  - compactor/naming.py
  - compactor/pipeline.py
  - compactor/report.py
  - identify_prompt.txt
  - pyproject.toml
  - compactor.json
  - tests/test_apply_cli.py
  - tests/test_audit.py
  - tests/test_gap_cap.py
  - tests/test_idempotency.py
  - tests/test_identify.py
  - tests/test_naming.py
  - tests/test_no_modification.py
  - tests/test_pipeline.py
  - tests/test_realdata_lock.py
  - tests/test_seam.py
findings:
  critical: 0
  warning: 3
  info: 7
  total: 10
  necessity: 0
status: issues_found
---

# Phase 02: Code Review Report

**Reviewed:** 2026-12-17T12:00:00Z
**Depth:** standard
**Files Reviewed:** 21
**Status:** issues_found

## Summary

All 21 in-scope files were read at standard depth, plus the supporting modules they
depend on (`compactor/scanner.py`, `compactor/grouping.py`, `compactor/__init__.py`,
`compactor/__main__.py`) and the upstream `MonitorAppweb/MonitorApp/grouping.py` for
cross-file tracing. The installed `ollama` 0.6.5 client was inspected to verify the
retry-classification contract (it wraps `httpx.ConnectError` into builtin
`ConnectionError` at `_client.py:148-149`, so `classify_retryable` is correct for
connection errors — not a finding).

The core destructive logic is carefully designed: rename-before-delete ordering,
unique datetime prefixes making rename-target collisions structurally impossible,
per-event error isolation, and a well-tested pure-function core. No BLOCKER-level
data-loss or security defect was found. The findings below are concentrated in the
**dry-run report path**, which silently diverges from the apply path it is supposed
to preview (WR-01, WR-02), and in a **latent CULL-02 invariant violation** that
requires a non-default curve (WR-03). The Info items are robustness/quality gaps.

Necessity review: the `$HOME/.claude/gsd-core/references/necessity-review.md` rubric
was read. No necessity findings are reported — the defensive guards considered
(`cull.py:_tier_position` final-tier fallback, `identify.py` defensive httpx/pydantic
imports) are documented defense-in-depth, which the rubric's negative space excludes.
`necessity: 0`.

## Narrative Findings (AI reviewer)

### Critical Issues

None. No data-loss, security, or crash-level defect was found in the destructive
path. Rename-target collisions are structurally impossible (unique per-file datetime
prefixes), and the per-event isolation boundary (SAFE-02) is correctly implemented.

### Warnings

### WR-01: Dry-run report diverges from the apply path — missing gap-cap and boundary-guard post-passes overstate culling

**File:** `compactor/cli.py:139-166`
**Issue:** The dry-run block computes the projection with `select_kept` only:
`kept_idx = select_kept(timestamps, cfg.cull_curve)` then
`would_cull = len(ev.members) - len(kept_idx)` (cli.py:142-143). The apply path
computes the keep-set as `select_kept -> apply_gap_cap -> guarded_kept`
(pipeline.py:190-193). Both post-passes only ADD indices, so the dry-run's
"Images would be culled" total is always >= what `--apply` actually culls, and
strictly greater whenever `apply_gap_cap` fires (a consecutive kept gap > 120s, e.g.
a 15s-cadence event in the outer 1-of-10 tier — the exact scenario
`test_realdata_lock.py` constructs) or whenever the curve culls boundary images. The
dry-run is the user's preview of the destructive run, and it misreports the outcome.
No test catches this: `test_apply_cli.py` mirrors the FULL pipeline for its projection,
and `test_report.py` tests `format_run_report` in isolation.
**Fix:** Mirror the apply path's full keep-set computation in the dry-run block:
```python
from compactor.cull import apply_gap_cap, guarded_kept, select_kept
from compactor.grouping import EVENT_GAP_SECONDS
...
kept_idx = select_kept(timestamps, cfg.cull_curve)
kept_idx = apply_gap_cap(timestamps, kept_idx, EVENT_GAP_SECONDS)
kept_idx = guarded_kept(timestamps, kept_idx)
would_cull = len(ev.members) - len(kept_idx)
```

### WR-02: Dry-run report counts already-compacted (marked) events as "processed"

**File:** `compactor/cli.py:144`
**Issue:** The dry-run sets `status = "skipped-in-progress" if ev.in_progress else
"processed"` — it never applies the idempotency gate. The apply path skips any event
whose label already contains `(` (pipeline.py:182-183, `is_uncompacted`). After a
previous `--apply` run, a subsequent dry-run therefore reports every already-compacted
event as "processed" (with a `would_cull` count), inflating the "Events processed"
total relative to what a following `--apply` would actually process. The same report
field (`would_cull`) also carries different semantics in the two modes (see WR-01),
so the dry-run preview and the destructive run disagree on both the event count and
the cull count.
**Fix:** Apply the same gate in the dry-run path, e.g.
```python
from compactor.pipeline import is_uncompacted
...
if ev.in_progress or not is_uncompacted(ev):
    status = "skipped-in-progress"   # or a distinct "skipped-compacted" status
else:
    status = "processed"
```
(If a distinct status is added, update the `EventRow` docstring and the report totals
 accordingly.)

### WR-03: Keep-set ordering (gap cap before boundary guards) can violate CULL-02 for a boundary-culling curve

**File:** `compactor/pipeline.py:190-193`
**Issue:** The pipeline computes `select_kept -> apply_gap_cap -> guarded_kept`.
`apply_gap_cap` guarantees "no consecutive kept gap exceeds EVENT_GAP_SECONDS" on its
output, but `guarded_kept` runs AFTER it and re-adds index `0` and `len-1`. With a
user-configured curve whose first tier culls boundaries (`keep_every > 1` — permitted
by `validate_config`, which only requires `keep_every >= 1`), `select_kept` can cull
the last image; `guarded_kept` then re-adds it after the cap has run, reintroducing a
kept gap exceeding the event gap. Concrete example: curve
`[CullTier(60,100), CullTier(None,100)]` over 265 images at 15s cadence leaves a
final kept gap of 885s (> 120s), breaking the CULL-02 invariant the phase exists to
guarantee ("the compactor never fragments the event clusters the user sees"). The
shipped `compactor.json` (first tier `keep_every: 1`) does not trigger this, so it is
latent — but the validator accepts boundary-culling curves, and
`test_realdata_lock.py` only exercises the shipped curve (where `guarded_kept` is a
no-op), so the suite cannot catch it.
**Fix:** Swap the order so the guards run before the cap:
`select_kept -> guarded_kept -> apply_gap_cap`. The cap then fills any span between
the re-added boundaries, restoring the invariant for every curve the validator
accepts. Add a regression test using a boundary-culling curve.

### Info

### IN-01: Species label is used unsanitized while the name is sanitized (asymmetric trust)

**File:** `compactor/pipeline.py:205` (and `compactor/naming.py`)
**Issue:** `_resolve_name` sanitizes the LLM-returned name (`sanitize_name`), but the
species label (`ev.animal`) is passed verbatim into `marked_name`. The species label
originates from detector-written filenames (a trust boundary). On Windows the
filesystem rejects `/ \ | * ?` and control characters in filenames, so this is
unreachable in the target environment — but on a Linux deployment, or with a detector
writing exotic labels, a species label containing a path separator would make the
rename target a subdirectory path (`Path.replace` -> OSError), and a control character
would produce a filename invisible to `EVENT_FILENAME_RE`. The asymmetry (name
sanitized, species not) is the defect.
**Fix:** Either sanitize the species label too, or assert its shape at the seam
(`compactor/grouping.py`) and document that the species label is trusted
detector-written data.

### IN-02: `sanitize_name` truncates AFTER trimming trailing dots/spaces — truncation can reintroduce them

**File:** `compactor/naming.py:60-64`
**Issue:** Step 4 trims trailing `.`/` `, then step 5 truncates to
`MAX_NAME_LENGTH`. If the truncation boundary lands on a space or dot (a name >= 64
characters whose 64th character is a space/dot after whitespace collapse), the
truncated result ends with a space/dot — which Windows silently strips on write, so
the filename on disk differs from the sanitized name, and two names differing only in
a trailing space at the boundary could collide on disk (`Path.replace` overwrites).
**Fix:** Truncate first, then trim trailing dots/spaces (swap steps 4 and 5), or
re-trim after truncation.

### IN-03: `NO_NAME_SENTINELS` matches only the exact `noname` token

**File:** `compactor/identify.py:50`
**Issue:** The sentinel set is `frozenset({"noname"})`, compared casefolded. A
user-edited prompt that instructs the model to return `No Name` (with a space) or
`no-name` would not be caught — the cat event would be marked `(No Name)`, collapsing
the D-11 distinction between `(UnNamed)` (a cat that failed identification) and
`(No Name)` (a species never named). The shipped `identify_prompt.txt` uses `NoName`
(no space), so this is latent, but the sentinel matching is whitespace-sensitive while
the prompt is explicitly user-editable.
**Fix:** Normalize the sentinel comparison (strip whitespace/hyphens before the
casefold comparison), or document that the sentinel must match the prompt's exact
token.

### IN-04: `identify_prompt.txt` typo — "organge"

**File:** `identify_prompt.txt:1`
**Issue:** "if it is organge return 'PUMPKIN'" — "organge" should be "orange". This
is a user-facing prompt sent to the vision model; a typo in a color word could degrade
identification quality (the model may not map "organge" to the orange-cat branch).
**Fix:** Correct to "orange".

### IN-05: `load_config` silently ignores unknown/typo'd config keys

**File:** `compactor/config.py:232-253`
**Issue:** `load_config` reads known keys with `raw.get(key, default)` but never
rejects unknown top-level keys. A typo (e.g. `auditlog` instead of `audit_log`, or
`cull_curv`) silently falls back to the default, contradicting the module's stated
fail-fast philosophy ("invalid config raises ConfigError ... never a silent wrong
default").
**Fix:** After building `cfg`, check for unrecognized top-level keys and raise
`ConfigError` naming them (or at minimum log a warning).

### IN-06: `main()` does not wrap `apply_events` in the unexpected-error handler

**File:** `compactor/cli.py:130-133`
**Issue:** The `scan_events` call is wrapped in try/except producing the clean
"compactor: unexpected error: <type>: <msg>" message + exit 2 (cli.py:120-128). The
`apply_events` call is not wrapped. `apply_events` catches per-event exceptions
internally, so it should not raise in practice — but if a bug in `apply_events` (or in
the `RunReport` construction) raises, the user gets a raw traceback, violating the
documented exit-code contract ("2 unexpected error — bug signal — clean message, never
a traceback").
**Fix:** Wrap the `apply_events` call in the same try/except as `scan_events` (or a
top-level handler around the whole pipeline).

### IN-07: `resolve_prompt_file` and `resolve_audit_log` are near-identical duplicated logic

**File:** `compactor/config.py:161-192`
**Issue:** The two functions have identical resolution logic (absolute -> as-is;
relative -> config file's parent; fallback -> cwd) duplicated verbatim. A future fix
to one (e.g. handling `~` or environment variables) must be mirrored in the other.
**Fix:** Extract a shared `_resolve_relative(value: str, config_path: Optional[str])
-> Path` helper and have both functions delegate to it.

---

_Reviewed: 2026-12-17T12:00:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
