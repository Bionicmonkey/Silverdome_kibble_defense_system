# Roadmap: The Compactor

## Overview

The Compactor is a periodic CLI batch transformer for the Silverdome Kibble Defense System's `events/` folder. Its core operation is **atomic per event**: for each uncompacted event, the compactor identifies (if cat) → determines name → culls → renames in a single pass, with the parenthetical marker written as part of that pass. There is never an interim window where an event is culled but not yet marked. The journey is ordered by risk: Phase 1 builds the grouping seam (importing MonitorAppweb's event logic, never reimplementing it) plus safety scaffolding — nothing destructive ships before the seam and rails exist. Phase 2 delivers the atomic event pipeline (identify → name → cull → rename as one operation). Phase 3 adds MonitorAppweb compatibility for renamed events and the prompt-testing workflow. Task Scheduler manages overlapping runs; no lock file is needed.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Foundation & Grouping Seam** - Grouping adapter, config, safety scaffolding (dry-run, settling filter, end-of-run report); no destructive action yet (completed 2026-12-17)
- [x] **Phase 2: Atomic Event Pipeline** - The unified identify → name → cull → rename single-pass operation per event (completed 2026-12-17)
- [ ] **Phase 3: Web Compatibility & Prompt Testing** - MonitorAppweb display support and prompt-testing workflow

## Phase Details

### Phase 1: Foundation & Grouping Seam
**Goal**: The compactor can identify events using MonitorAppweb's exact grouping logic, with safety rails (dry-run, settling filter, end-of-run report) in place. No destructive action yet — prove the plan is right on real data.
**Mode:** mvp
**Depends on**: Nothing (first phase)
**Requirements**: GROUP-01, GROUP-02, GROUP-03, CONF-01, CONF-02, CONF-03, SAFE-01, SAFE-02, SAFE-04
**Success Criteria** (what must be TRUE):
  1. Running the compactor in dry-run mode against the real events directory reports exactly which images would be culled per event, without modifying any files.
  2. The compactor's event grouping produces identical clusters to MonitorAppweb's timeline (verified by comparing output on real data).
  3. The compactor skips in-progress events younger than the settling threshold.
  4. The end-of-run report lists events processed, images that would be culled, and errors.
  5. The cull tier curve, settling threshold, events directory, and Ollama endpoint are config-driven (tunable without code changes).
**Plans**: 3/3 plans complete
- [x] 01-01-PLAN.md
- [x] 01-02-PLAN.md
- [x] 01-03-PLAN.md

### Phase 2: Atomic Event Pipeline
**Goal**: For each uncompacted event, the compactor performs identify (if cat) → determine name → cull → rename in a single atomic pass. The parenthetical marker is written as part of that pass, so there is never an interim window where an event is culled but not yet marked.
**Mode:** mvp
**Depends on**: Phase 1
**Requirements**: CULL-01, CULL-02, CULL-03, CULL-04, CULL-05, IDENT-01, IDENT-02, IDENT-03, IDENT-04, IDENT-05, IDEM-01, IDEM-02, IDEM-03
**Success Criteria** (what must be TRUE):
  1. Cat events (normalized label "cat") are identified by name via qwencritter25; opossum and other-species events are culled but never given a real name.
  2. Each cat event is probed with 3 images; a 2/3 majority name wins, and inconsistent results are recorded as `CAT (UnNamed)`.
  3. After an apply run, every uncompacted event has been compacted and renamed in a single atomic pass — the parentheses marker is written as part of that pass, so there is never an interim window where an event is culled but not yet marked.
  4. All images in a compacted event are renamed to `<datetime> <species> (<name>).jpg`, with the datetime prefix preserved byte-for-byte; kept-image gaps never exceed 120s (verified by the web app's own grouping logic).
  5. The compactor never touches events whose filenames already contain a parenthetical marker, never deletes boundary images or an event's only image, and LLM-returned names are sanitized for Windows filename legality.
**Plans**: 3/3 plans complete
**Wave 1**
- [x] 02-01-PLAN.md — The atomic per-event pass: cull curve + gap cap + CULL-05 guards, rename-before-delete ordering, filename-as-state idempotency (CULL-01..05, IDEM-01..03)

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 02-02-PLAN.md — Cat identification & naming: Ollama wrapper, probe selection, majority vote, name sanitization (IDENT-01..05)

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 02-03-PLAN.md — Real-data validation gate: audit log, dry-run parity gate, destructive apply run, regression lock (all 13)

### Phase 3: Web Compatibility & Prompt Testing
**Goal**: MonitorAppweb displays renamed events correctly alongside the legacy format, and the user can validate the identification prompt against a labeled test set before naming goes live.
**Mode:** mvp
**Depends on**: Phase 2
**Requirements**: WEB-01, WEB-02, TEST-01, TEST-02
**Success Criteria** (what must be TRUE):
  1. The user can view renamed events in the MonitorAppweb timeline with the full label (e.g. `CAT (WHISKERS)`), and legacy `<species>` events continue to display unchanged.
  2. Renamed events still render as single timeline clusters.
  3. The identification prompt is a standalone text file that the user can run against a test set of event images via quickvalidator/ollama-batcher and iterate on before naming goes live.
**Plans**: 2/2 plans executed
**UI hint**: yes

**Wave 1** *(plans are file-disjoint — safe to serialize in either order or run parallel)*
- [x] 03-01-PLAN.md — MonitorAppweb renamed-event display: species helper + /api/events `species` field + timeline/dashboard icon-highlight consumption (WEB-01, WEB-02)
- [x] 03-02-PLAN.md — Prompt-development workflow: D-05 return contract + smoke-verified ollama-batcher invocation + TEST-01 wiring map (TEST-01, TEST-02)

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Foundation & Grouping Seam | 3/3 | Complete    | 2026-12-17 |
| 2. Atomic Event Pipeline | 3/3 | Complete    | 2026-12-17 |
| 3. Web Compatibility & Prompt Testing | 2/2 | In Progress | - |
