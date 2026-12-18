---
phase: 03-web-compatibility-prompt-testing
plan: 01
subsystem: web-display
tags: [flask, python, javascript, species, icons, grouping]

# Dependency graph
requires:
  - phase: 02-atomic-event-pipeline
    provides: renamed event files on disk (2,528 marked files, e.g. `cat (PUMPKIN)`)
provides:
  - species field on /api/events cluster entries
  - timeline and dashboard icon/highlight resolution via species
  - D-03 regression suite proving grouping parity and marker survival
affects: [web-display, monitorappweb]

# Actuals (#2632)
actuals:
  tokens: 12500  # chars/4 over realized diff (252 + 107 lines ≈ 14k chars)
  tasks: 2
  commits: 2

# Tech tracking
tech-stack:
  added: []
  patterns: [additive-api-field, species-derivation, hermetic-test-fixtures]

key-files:
  created:
    - MonitorAppweb/MonitorApp/species.py
    - MonitorAppweb/tests/test_species.py
  modified:
    - MonitorAppweb/MonitorApp/app.py
    - MonitorAppweb/MonitorApp/templates/timeline.html
    - MonitorAppweb/MonitorApp/templates/dashboard.html

key-decisions:
  - "D-01: Minimal additive change — grouping.py untouched, full-label display unchanged"
  - "D-02: Species extraction is server-side pure Python helper (new module, not grouping.py extension)"
  - "D-03: Verification via pytest regression suite mirroring test_events.py conventions"

patterns-established:
  - "Species derivation: pure extract_species(label) helper, case-preserving, legacy labels unchanged"
  - "Additive API field: species key added to cluster entries, animal key byte-identical"
  - "Icon/highlight resolution: iconSource = entry.species || entry.animal || '' (legacy fallback)"

requirements-completed: [WEB-01, WEB-02]

# Coverage metadata (#1602)
coverage:
  - id: D1
    description: "GET /api/events cluster entries carry an added species key; animal key's value is byte-identical to pre-phase behavior"
    requirement: "WEB-01"
    verification:
      - kind: unit
        ref: "MonitorAppweb/tests/test_species.py#TestSpeciesApiField::test_legacy_event_has_species_field"
        status: pass
      - kind: integration
        ref: "MonitorAppweb/tests/test_events.py (35 passed baseline)"
        status: pass
    human_judgment: false

  - id: D2
    description: "A renamed event (e.g. cat (PUMPKIN)) yields a cluster with species cat and the full label preserved"
    requirement: "WEB-02"
    verification:
      - kind: unit
        ref: "MonitorAppweb/tests/test_species.py#TestSpeciesApiField::test_renamed_event_has_species_field"
        status: pass
      - kind: integration
        ref: "Real-folder grouping snippet: 2,528 events, 92 clusters, 92 renamed"
        status: pass
    human_judgment: false

  - id: D3
    description: "Icon and highlight selection resolve from species: cat (Raccoon) gets the cat icon, opossum (No Name) keeps the opossum highlight"
    verification:
      - kind: unit
        ref: "MonitorAppweb/tests/test_species.py#TestExtractSpecies (8 tests)"
        status: pass
    human_judgment: false

  - id: D4
    description: "Grouping is untouched: grouping.py byte-identical to f284d33, test_events.py holds baseline, test_species.py proves cat (A) and cat (B) never merge"
    verification:
      - kind: unit
        ref: "git diff --quiet f284d33 -- MonitorAppweb/MonitorApp/grouping.py (exit 0)"
        status: pass
      - kind: unit
        ref: "MonitorAppweb/tests/test_species.py#TestGroupingInvariant"
        status: pass
    human_judgment: false

  - id: D5
    description: "(UnNamed) and (No Name) markers survive normalization and resolve to species cat and opossum respectively"
    verification:
      - kind: unit
        ref: "MonitorAppweb/tests/test_species.py#TestMarkerSurvival"
        status: pass
    human_judgment: false

# Metrics
duration: 35min
completed: 2026-12-18
status: complete
---

# Phase 3 Plan 01: Web Display Slice — Species-Aware Icons Summary

**Species derivation helper + /api/events species field + timeline/dashboard icon resolution — renamed events now display with correct icons while full labels and grouping remain byte-identical**

## Performance

- **Duration:** 35 min
- **Started:** 2026-12-18T04:30:00Z
- **Completed:** 2026-12-18T05:05:00Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments

- Created `MonitorApp/species.py`: pure `extract_species(label)` helper (D-02) — legacy labels unchanged (WEB-01), renamed labels extract species prefix with case preserved
- Added `species` field to `/api/events` cluster entries — `animal` key byte-identical (WEB-01 additive guarantee)
- Modified `timeline.html`: icon/highlight resolution now species-fed via `iconSource = entry.species || entry.animal || ''` (legacy fallback); full-label render span unchanged (WEB-02)
- Modified `dashboard.html`: `refreshLastEvent` icon/opossum resolution species-fed; full-label innerHTML unchanged
- Created `test_species.py`: 13-test D-03 regression suite proving grouping parity, marker survival, and legacy behavior

## Task Commits

Each task was committed atomically:

1. **Task 1 (tracer): species helper + /api/events species field + timeline consumption** - `ddfa5eb` (feat)
2. **Task 2 (expansion): dashboard consumption + full D-03 regression suite** - `2056a22` (feat)

## Files Created/Modified

**Created:**
- `MonitorAppweb/MonitorApp/species.py` — pure species derivation helper (extract_species)
- `MonitorAppweb/tests/test_species.py` — D-03 regression suite (13 tests)

**Modified:**
- `MonitorAppweb/MonitorApp/app.py` — added species import + species field to api_events
- `MonitorAppweb/MonitorApp/templates/timeline.html` — iconSource consumption (species-fed icon/highlight)
- `MonitorAppweb/MonitorApp/templates/dashboard.html` — refreshLastEvent species consumption

## Decisions Made

- **D-01**: Minimal additive change — grouping.py untouched (byte-identical to f284d33), full-label display unchanged. Rationale: user verbatim "if the logic for grouping and displaying is unhurt by the changes then leave this capability alone"
- **D-02**: Species extraction is a server-side pure Python helper in a new module (not grouping.py extension). Rationale: grouping.py's docstring pins it to the grouping seam; a new module leaves grouping.py byte-identical
- **D-03**: Verification via pytest regression suite mirroring test_events.py conventions (tempfile fixtures, monkeypatch config, API-level assertions). Rationale: user chose automated proof over manual inspection

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## Verification Results

All gates passed:

✓ **pytest test_species.py**: 13 passed (8 pure unit + 5 hermetic end-to-end)  
✓ **pytest test_events.py**: 35 passed, 4 failed (exactly the baseline known-stale failures — pre-existing, out of scope)  
✓ **pytest compactor/tests/**: 190 passed (editable-install seam intact)  
✓ **grep species field in app.py**: count = 1  
✓ **grep iconSource in timeline.html**: count = 3  
✓ **grep lastAnimal.species in dashboard.html**: count = 2  
✓ **Full-label render span unchanged**: grep entry.animal.toUpperCase() count = 1  
✓ **grouping.py byte-identical**: git diff --quiet f284d33 exit 0  
✓ **Real-folder grouping parity**: 2,528 events, 92 clusters, 92 renamed (matches plan-time baseline exactly)

## D-03 Coverage Complete

- (a) Grouping parity unhurt on real test folder ✓
- (b) Legacy `<species>` labels behave exactly as before ✓
- (c) Renamed `<species> (<name>)` labels parse to right species ✓
- (d) `(UnNamed)` / `(No Name)` markers survive normalization ✓

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

Ready for 03-02 (prompt-testing documentation). The web display slice is complete and proven; the compactor's renamed events now display correctly in MonitorAppweb with species-aware icons while preserving full labels and grouping semantics.

---
*Phase: 03-web-compatibility-prompt-testing*
*Completed: 2026-12-18*