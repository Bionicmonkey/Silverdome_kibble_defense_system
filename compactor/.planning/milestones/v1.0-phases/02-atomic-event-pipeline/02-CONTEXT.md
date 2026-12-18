# Phase 2: Atomic Event Pipeline - Context

**Gathered:** 2026-12-17
**Status:** Ready for planning

<domain>
## Phase Boundary

For each **uncompacted** event (no parenthetical marker in its filename), the compactor performs **identify (if cat) → determine name → cull → rename** as a single atomic pass. The parenthetical marker is written as part of that pass, so there is never an interim window where an event is culled but not yet marked.

Requirements in scope: CULL-01..05, IDENT-01..05, IDEM-01..03.

Out of scope for this phase (later phases): MonitorAppweb display of renamed events (WEB-01/02, Phase 3), prompt-testing workflow (TEST-01/02, Phase 3), live-data conflict handling / lock file (v2), opossum naming (out of scope — cats only).

**Core invariant (the phase's whole point):** an event is either fully compacted (marked + culled + renamed) or fully untouched. A mid-execution stop leaves an un-culled remainder that the next run reprocesses; because each file is culled exactly once and then marked forever, the system converges.

</domain>

<decisions>
## Implementation Decisions

### Atomicity & failure semantics
- **D-01:** **Commit ordering — determine the name FIRST, then rename + cull in a single pass through the files.** The name is resolved before any filesystem mutation: opossum/other-species → fixed `(No Name)`; cat → LLM identification. Only then are the event's files renamed (marked) and culled. A mid-execution stop leaves an un-culled remainder; the next run applies the logic to that remainder. The user expects eventual convergence ("if the LLM is accurate it would eventually re-group after the 2nd pass completes"). — **Reversibility:** costly — this ordering is the architectural guarantee behind "never culled-but-unmarked"; changing it later means restructuring the per-event pass and re-deriving the idempotency argument.
  - **Planner note (C2 surface):** filename-as-state idempotency means the next run skips *marked* files, so the "remainder" it reprocesses is the unmarked subset — the cull curve gets applied to that subset's own (moved) boundaries. This is bounded, not progressive: each file is culled exactly once, then marked forever. Researcher should confirm the convergence argument holds for the real event distribution (median 46 images, max 265).
- **D-02:** **LLM identify failure → ~3 retries, then `UnNamed` fallback (permanent).** Make more than one attempt to hit the Ollama server (e.g. 3 retries); if all fail, default to `UnNamed` and apply cull + rename — permanently losing the opportunity to name that event. The user explicitly accepts this trade-off (frees disk space now; the event is frozen as `cat (UnNamed)`).
- **D-03:** **Partial rename (file lock) → leave partial, log the error.** The user accepts timeline fragmentation in this rare case (a file locked mid-rename splits the event into marked + unmarked clusters). No rollback.
- **D-04:** **No post-cull invariant check.** The compactor does NOT re-run `group_events` on the kept set to verify a single cluster. Trust the curve + the CULL-02 120s gap cap. (User declined the safety net.)

### Ollama endpoint & down behavior
- **D-05:** **Default endpoint `http://192.168.1.186:11434`** (LAN host, matches newdetector's `system.json`). The config key already ships with this value from Phase 1; the VALUE is now confirmed. Config stays overridable (user can point at `localhost` for local testing).
- **D-06:** **Retry trigger = connection/timeout errors only (network-level).** A garbage/empty response is NOT retried — it falls straight through to the majority-vote logic (inconsistent → `UnNamed`). Retrying a genuinely bad prompt output won't help.
- **D-07:** **Client = `ollama` Python package, pinned `>=0.6,<0.7`.** Images passed as base64 strings; response parsed handling BOTH `message.content` as string AND as array of `{text}` parts (vision models can return array content).
- **D-08:** **Prompt is user-provided.** For initial testing the user supplied a simple ternary classifier prompt (see `<specifics>`). The real roster prompt comes later; Phase 2 must read the prompt from a file (TEST-01 makes it a standalone text file in Phase 3, but Phase 2 needs it to exist to make any LLM call).

### Named-event grouping semantics
- **D-09:** **Named events are their own timeline clusters.** After rename, `cat (MrWhiskers)` is a distinct label that chains ONLY with other `cat (MrWhiskers)` images (same date, gap ≤120s) — it will NOT chain with unnamed `cat` events. Each named cat is its own timeline entry. This is the point of naming (distinguishing individual cats). — **Reversibility:** costly — undoing would require changing the rename format contract or making MonitorAppweb parse the name out for grouping (Phase 3 WEB-COMPAT), and would merge distinct cats back into one cluster.
- **D-10:** **Preserve the LLM's name casing** in the filename (whatever the model returns — title case, lowercase, etc.). *Flagged risk:* since grouping chains on strict label equality, inconsistent casing from the LLM (e.g. `MrWhiskers` vs `mrwhiskers`) could split one cat into two clusters. The user accepts this model-consistency risk.
- **D-11:** **`(UnNamed)` and `(No Name)` stay distinct.** `(UnNamed)` = a cat that failed identification (IDENT-03); `(No Name)` = a species never named, i.e. opossum/"bad animals" (IDEM-02). The distinction carries semantic meaning even though both merely mark the event as compacted (parentheses present → never touched again).

### Probe selection for naming
- **D-12:** **Probes are evenly spaced within the event, but exclude the outlier ends** (first ~3–4 and last ~3–4 images) when the event is large enough. Rationale (user): as the cat approaches and leaves it is smaller and harder to see details; the middle images show the cat **on the porch, fully visible** — that is what the LLM should judge. "If possible" — when the event is too small to exclude the ends, use what's available. Exact margin (3 vs 4, configurable?) is a planner detail.
- **D-13:** **Fewer images than `probe_count` → send all available, scale the vote.** A 2-image event sends 2 probes; the majority threshold scales (2/2 agreement). Graceful degradation — rare in real data (median 46 images, 0 single-image events) but the code must not crash.

### Claude's Discretion
No gray area was deferred to Claude as "you decide" — every question received a concrete user choice. The items below are implementation details left for the planner/researcher, not user decisions:
- **Exact outlier margin** for probe exclusion (3 vs 4 per end; configurable vs fixed).
- **Majority-vote agreement rules:** is name agreement case-sensitive? What if the LLM returns a name not in the roster? (The test prompt returns fixed strings; the real roster prompt will constrain this.)
- **What counts as a "cat" label** for IDENT-02 eligibility (exact match on the normalized label "cat"? prefix/contains?).
- **`--apply` flag design:** C1 prevention says dry-run by default with an explicit `--apply` to mutate; Phase 1 ships dry-run only, Phase 2 adds the mutating path.
- **Name sanitization (IDENT-05):** Windows filename legality (illegal chars, trailing dots/spaces, inner parentheses) — mirror ollama-batcher's `SanitizeFileName`.
- **Rename mechanism:** use `Path.replace()` (atomic overwrite on Windows) over `Path.rename()`; wrap delete/rename in bounded retry with backoff (file locks).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase & requirements
- `.planning/ROADMAP.md` — Phase 2 goal, 5 success criteria, requirement mapping (CULL/IDENT/IDEM)
- `.planning/REQUIREMENTS.md` — CULL-01..05, IDENT-01..05, IDEM-01..03 definitions; traceability table
- `.planning/PROJECT.md` — core value, Key Decisions table, real-data statistics (6,183 images; 92 multi-image events; median span 4.7 min; ~6s cadence; median 46 images/event, max 265)

### Research (background — partially superseded)
- `.planning/research/PITFALLS.md` — C1 (irreversible data loss), C2 (idempotency / progressive over-cull), C3 (grouping drift), C4 (rename format breaks web-app regex). Use for pitfall awareness, NOT as the phase plan.
- `.planning/research/SUMMARY.md` — research synthesis. **Superseded** by the 3-phase roadmap and filename-as-state idempotency (no SQLite, no lock file in v1).

### Prior phase context
- `.planning/phases/01-foundation-grouping-seam/01-CONTEXT.md` — Phase 1 decisions D-01..D-10 (grouping seam, editable install, events-dir topology, settling threshold, JSON config). Phase 2 builds directly on these.

### MonitorAppweb (the seam source — sibling project at `../MonitorAppweb`)
- `../MonitorAppweb/MonitorApp/grouping.py` — the extracted pure grouping module (created Phase 1): `EVENT_GAP_SECONDS`, `EVENT_FILENAME_RE`, `normalize_animal_label`, `group_events`, `enumerate_events`. The compactor imports this, never reimplements (GROUP-01/02/03).
- `../MonitorAppweb/MonitorApp/app.py` — original home of the grouping logic; re-exports from `grouping.py`.
- `../MonitorAppweb/MonitorApp/config.py` — `EVENTS_DIR` aligned to the test folder `C:\AnimalDetectorRoot\events` (Phase 1 D-05).
- `../MonitorAppweb/tests/test_events.py` — established pytest fixture conventions (tempfile synthetic events dir, monkeypatch config) to mirror.

### Compactor (Phase 1 assets — the foundation Phase 2 extends)
- `compactor/cull.py` — `select_kept(timestamps, curve)` PURE distance-based keep-rate curve. Phase 2 wires deletion against this exact pinned contract. Contains NO gap constant (GROUP-02).
- `compactor/scanner.py` — `scan_events(cfg, run_time)` → `ScannedEvent` list via the seam; settling filter (SAFE-04) flags `in_progress`.
- `compactor/grouping.py` — THE adapter seam; the only compactor module that imports MonitorApp. Enforced by `tests/test_seam.py`.
- `compactor/config.py` — JSON config + validation; Ollama keys reserved (endpoint/model/timeout/keep_alive/num_ctx), `probe_count` reserved for Phase 2.
- `compactor/cli.py` — argparse CLI, exit-code contract (0 success / 1 config-usage / 2 unexpected). Phase 1 is dry-run only; Phase 2 adds the mutating `--apply` path.
- `compactor/report.py` — console run report (SAFE-02 structure).
- `compactor.json` — the live config (events_dir `C:\AnimalDetectorRoot\events`, cull curve 1/1·1/4·1/6·1/10, probe_count 3, Ollama endpoint `http://192.168.1.186:11434`).

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `compactor/cull.py::select_kept` — the pure cull curve. Phase 2 deletes against its pinned contract (boundary images always kept is emergent; Phase 2 owns the explicit CULL-05 guard).
- `compactor/scanner.py::scan_events` — already returns `ScannedEvent` with `in_progress` flag; Phase 2 filters settled + uncompacted events from this.
- `compactor/grouping.py` — the seam; `EVENT_GAP_SECONDS` is imported (never a literal), so the 120s cap (CULL-02) and settling threshold track the web app automatically.
- `compactor/config.py` — Ollama keys + `probe_count` already reserved; Phase 2 populates them.
- `MonitorApp.grouping` (via editable install) — `group_events`, `enumerate_events`, `normalize_animal_label`, `EVENT_FILENAME_RE`, `EVENT_GAP_SECONDS`.

### Established Patterns
- `pathlib.Path` throughout; JSON config; stdlib `logging`; pytest with tempfile/monkeypatch fixtures.
- Filename-as-state idempotency (parentheses marker) — no SQLite, no lock file in v1.
- Exit-code contract: 0 success / 1 config-usage / 2 unexpected; clean `compactor:`-prefixed stderr, never a traceback.
- Per-event error isolation (SAFE-02): one bad event never aborts the run.

### Integration Points
- Compactor imports `MonitorApp.grouping` via editable install (`pip install -e ../MonitorAppweb`); `__editable__.monitorapp-0.1.0.pth` confirmed present in `.venv`.
- Ollama endpoint `http://192.168.1.186:11434` (LAN host) — model `qwencritter25`.
- Events test folder `C:\AnimalDetectorRoot\events` (6,183 files); refresh source `E:\events`.
- Rename target format `<datetime> <species> (<name>).jpg` with `<datetime>` = the original `YYYYMMDD_HH_MM_SS` prefix preserved byte-for-byte (C4: any other format silently breaks `EVENT_FILENAME_RE` and the image vanishes from the web app).

</code_context>

<specifics>
## Specific Ideas

- **Initial test prompt (user-provided, verbatim):** *"Look at the cat in this picture - if it is organge return 'PUMPKIN' only if gray return 'FLUFFY' only.  if there is no cat return 'NoName'"* — a ternary classifier (orange→PUMPKIN, gray→FLUFFY, no cat→NoName) to prove the pipeline end-to-end before the real roster prompt exists. (Note: "organge" is the user's spelling; recorded verbatim. The test prompt's `NoName` response and the failure-fallback `UnNamed` are two distinct strings — planner should decide how they interact.)
- **Probe selection rationale (user):** exclude the outlier ends because "as the cat approaches and leaves they are smaller and harder to see details — we want the cat to get to the porch and be fully visible." The positional heuristic (drop first/last ~3–4) approximates "cat fully visible on the porch."
- **Convergence assumption (user):** a mid-execution stop leaves an un-culled remainder; the next run reprocesses it; "in theory if the LLM is accurate it would eventually re-group after the 2nd pass completes."

</specifics>

<deferred>
## Deferred Ideas

None — the discussion stayed within the Phase 2 boundary. No scope creep was introduced.

(Carried-forward v2 items remain tracked in REQUIREMENTS.md: OPS-01 Task Scheduler auto-registration, OPS-02 live-data conflict handling, OPS-03 quarantine mode, OPS-04 machine-readable cat roster, OPS-05 opossum naming, SAFE-03 lock file.)

</deferred>

---

*Phase: 2-Atomic Event Pipeline*
*Context gathered: 2026-12-17*