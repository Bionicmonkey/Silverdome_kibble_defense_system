# Phase 1: Foundation & Grouping Seam - Context

**Gathered:** 2026-12-17
**Status:** Ready for planning

<domain>
## Phase Boundary

The compactor identifies events using MonitorAppweb's **exact** grouping logic, behind a single adapter seam, with safety rails in place: dry-run mode, a settling filter, and an end-of-run report. **No destructive action ships in this phase** — it proves the plan is right on real data before any deletion exists.

Requirements in scope: GROUP-01, GROUP-02, GROUP-03, CONF-01, CONF-02, CONF-03, SAFE-01, SAFE-02, SAFE-04.

Out of scope for this phase (later phases): actual cull/deletion (CULL-01..05, Phase 2), cat identification & naming (IDENT-*, Phase 2), idempotency marker (IDEM-*, Phase 2), web-app display of renamed events (WEB-*, Phase 3), prompt testing (TEST-*, Phase 3).

</domain>

<decisions>
## Implementation Decisions

### Grouping seam (the core of Phase 1)
- **D-01:** Extract a clean `MonitorApp/grouping.py` holding the grouping logic — `EVENT_GAP_SECONDS`, `EVENT_FILENAME_RE`, `normalize_animal_label`, `group_events`, `enumerate_events`, `_make_cluster`. `MonitorApp/app.py` re-exports from it so MonitorAppweb's existing tests keep passing. The compactor imports the pure module, so it carries **no Flask dependency and no import-time side effects**. — **Reversibility:** costly — undo requires re-inlining `grouping.py` back into `app.py` and updating MonitorAppweb's imports/tests.
  - **Ground truth:** the grouping logic currently lives in `MonitorApp/app.py` (a Flask app), **not** a `grouping.py`. The project CLAUDE.md describes `grouping.py` as if it exists; it does not. Phase 1 creates it.
- **D-02:** The compactor resolves `MonitorApp.grouping` via **editable install** (`pip install -e ../MonitorAppweb` into the compactor's venv); the compactor's `pyproject.toml` declares MonitorApp as a file dependency. MonitorAppweb's `pyproject.toml` must gain its runtime deps (Flask) — it currently omits them. Chosen over `sys.path` insertion for a clean dependency story that survives path moves.

### Events directory topology (CONF-01)
- **D-03:** The **config file is definitive** for the events directory — no meaningful hardcoded default; the config value is authoritative. (Resolves research open question Q1 / pitfall C3.)
- **D-04:** Directory roles on the dev machine:
  - `C:\AnimalDetectorRoot\events` (6,183 files) = **test folder** — run the process on this.
  - `E:\events` (6,183 files) = **saved copy** used to refresh `C:\` for another round of testing.
  - `C:\altcode\AnimalDetector\events` (3,391 files) = **legacy/stale** (old file naming) — **not used**.
  - The **live production directory is on the production machine**, not this one.
- **D-05:** MonitorAppweb's `config.py` (currently hardcoding `EVENTS_DIR = C:\altcode\AnimalDetector\events`) is **aligned to the test folder** during Phase 1 so the web app timeline and the compactor agree while verifying grouping parity on real data. Mechanism: **hardcode** the new path (`C:\AnimalDetectorRoot\events`) in MonitorAppweb's `config.py` — minimal change to the sibling project. (Accepted trade-off: re-introduces a hardcoded path; C3 drift risk if the tree moves.)

### Settling filter (SAFE-04)
- **D-06:** "In-progress" is measured by **newest-image age**: skip an event if `(run_time − newest image timestamp) < threshold`. This is SAFE-04's literal wording and directly reflects detector activity.
- **D-07:** The default settling threshold is **3× `EVENT_GAP_SECONDS`** (currently 3×120 = 360s), derived from the **imported** gap constant so it tracks automatically if the gap ever changes (e.g., 120→200 ⇒ 600s). Config-driven/overridable per CONF-03, but the default derives from the gap rather than being a magic number. *(User reversed an earlier "absolute seconds" pick in favor of this — rationale: "if the 120s becomes 200 we dont accidentally have a conflict.")*

### Run report (SAFE-01 / SAFE-02)
- **D-08:** The dry-run / end-of-run report is **console only** (stdout). No file artifact in Phase 1.
- **D-09:** Granularity is **per-event summary** — counts of kept / culled / errors per event. The user clarified that success criterion 1's "exactly which images would be culled per event" means the precise **count** per event, not individual filenames.

### Config format (CONF-01/02/03)
- **D-10:** The compactor's config file is **JSON**. Matches the ecosystem (newdetector's `system.json` / `animals.json`) and the project CLAUDE.md ("JSON file(s)", "no pydantic"). Resolves the research-docs disagreement (STACK.md said JSON, ARCHITECTURE.md said TOML).

### Claude's Discretion
No gray area was deferred to Claude — every question received a concrete user choice. The items below are left for the planner/researcher, not user decisions:
- **Cull-curve boundary:** success criterion 1 requires cull *counts* in Phase 1, but CULL-01..05 are traced to Phase 2. Resolution: Phase 1 computes the curve as a **pure function** (`select_kept(timestamps, curve) → kept indices`, no I/O) and reports counts; Phase 2 adds deletion (CULL-04/05) and wires it into the pipeline. Planner should reflect this in the plan and traceability.
- **Parity verification (success criterion 2):** the compactor imports `grouping.py`, so parity is by construction; verify with an automated test running both groupers on the test folder. Test-strategy detail for the planner/researcher.
- **Ollama endpoint default (CONF-02):** Phase 1 ships the config *key*; the actual value (localhost vs `192.168.1.186:11434`) is a Phase 2/4 decision since Phase 1 makes no LLM calls.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase & requirements
- `.planning/ROADMAP.md` — Phase 1 goal, 5 success criteria, requirement mapping (GROUP/CONF/SAFE)
- `.planning/REQUIREMENTS.md` — GROUP-01..03, CONF-01..03, SAFE-01/02/04 definitions; traceability table
- `.planning/PROJECT.md` — core value, Key Decisions table, real-data statistics (6,183 images; 92 multi-image events; median span 4.7 min; ~6s cadence)

### Research (background — partially superseded)
- `.planning/research/SUMMARY.md` — research synthesis. **Note:** its 6-phase plan and its SQLite-state-store / lock-file recommendations are **superseded** by the 3-phase roadmap and the filename-as-state idempotency decision (no SQLite, no lock file in v1). Use for pitfall awareness (C1–C9), not as the phase plan.
- `.planning/research/PITFALLS.md` — C3 (grouping drift / events-dir mismatch), C5 (slow-cadence fragmentation), C6 (label normalization), C9 (file locking)

### MonitorAppweb (the seam source)
- `MonitorAppweb/MonitorApp/app.py` — current home of the grouping logic: `EVENT_GAP_SECONDS` (L31), `EVENT_FILENAME_RE` (L111), `normalize_animal_label` (L126), `enumerate_events` (L150), `group_events` (L209), `_make_cluster` (L259). Imports Flask at module level (the side effect D-01 removes from the compactor's path).
- `MonitorAppweb/MonitorApp/config.py` — hardcodes `EVENTS_DIR = C:\altcode\AnimalDetector\events` and `ANIMAL_DETECTOR_PATH`; aligned to the test folder per D-05.
- `MonitorAppweb/tests/test_events.py` — established pytest fixture conventions to reuse (tempfile synthetic events dir, monkeypatch config paths).
- `MonitorAppweb/pyproject.toml` — currently missing runtime deps (Flask); must be added per D-02.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `MonitorApp/app.py` grouping functions — extracted to `MonitorApp/grouping.py` (D-01) and imported by the compactor; this is the "identical by construction" seam.
- `MonitorAppweb/tests/test_events.py` — pytest fixture patterns (tempfile synthetic events dir, monkeypatch config) to mirror for the compactor's parity + grouping tests.
- `EVENT_FILENAME_RE`, `normalize_animal_label`, `group_events`, `enumerate_events`, `EVENT_GAP_SECONDS` — the exact symbols the compactor must import, never reimplement (GROUP-01/02/03).

### Established Patterns
- `pathlib.Path` throughout MonitorAppweb; JSON config; stdlib `logging`; pytest with tempfile/monkeypatch fixtures.
- Filename-as-state idempotency (parentheses marker) — decided at the roadmap level; no SQLite state store, no lock file in v1.

### Integration Points
- Compactor imports `MonitorApp.grouping` (after extraction) via editable install.
- MonitorAppweb `config.py` events dir aligned to `C:\AnimalDetectorRoot\events` for parity verification.
- The compactor's events dir is config-driven (CONF-01); test folder `C:\AnimalDetectorRoot\events`, refresh source `E:\events`.

</code_context>

<specifics>
## Specific Ideas

- Events-dir topology (user freeform): "the config file should be definitive. none of the directories i provided are the live directory, it lives on the production machine. use c:\animaldetectorroot\events as the test folder to run the process on, use e:\events as the saved copy to refresh c: to do another round of testing. c:\altcode\animaldetector\events is legacy from when the code used to run on this machine and may not be up to date in terms of file naming and should not be used."
- Settling threshold (user freeform): "actually on reflection 3x the defined (currently) 120s gap seems better - so if the 120s becomes 200 we dont accidentally have a conflict."

</specifics>

<deferred>
## Deferred Ideas

- **Ollama endpoint default value** (localhost vs `192.168.1.186:11434`) — Phase 1 ships the config key (CONF-02); the value is a Phase 2/4 decision (Phase 1 makes no LLM calls).
- **Cull-curve boundary & parity-verification test design** — planner/researcher to resolve (see Claude's Discretion above); not user-facing scope changes.

None of the discussion introduced scope creep — all decisions stayed within the Phase 1 boundary.

</deferred>

---

*Phase: 1-Foundation & Grouping Seam*
*Context gathered: 2026-12-17*