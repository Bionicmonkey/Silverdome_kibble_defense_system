# Requirements: The Compactor

**Defined:** 2026-12-17
**Core Value:** The compactor must think about event ranges exactly the way MonitorAppweb does — same grouping algorithm, same 120s gap, same label normalization — so culling and renaming never fragment or corrupt the event clusters the user sees in the timeline.

## v1 Requirements

Requirements for initial release. Each maps to roadmap phases.

### Grouping Fidelity (SHARE-GROUPING)

- [x] **GROUP-01**: The compactor groups event images using MonitorAppweb's exact grouping logic (120s chaining, same-date, normalized label), imported — never reimplemented — so range semantics are identical by construction.
- [x] **GROUP-02**: The compactor imports `EVENT_GAP_SECONDS` from MonitorAppweb rather than hardcoding 120, so the gap cap tracks the web app's constant automatically.
- [x] **GROUP-03**: The compactor reuses `normalize_animal_label` so `opossum` and `opossum_consensus` chain as the same animal (no fragmentation).

### Culling (CULL)

- [x] **CULL-01**: The compactor culls redundant images from multi-image events using a distance-based step-tier keep-rate curve: keep all images ≤60s from an event boundary; every 4th from 1–4 min out; every 6th from 4–8 min; every 10th beyond 8 min.
- [x] **CULL-02**: The compactor enforces a hard cap that kept-image gaps never exceed 120s (the web app's `EVENT_GAP_SECONDS`), so events stay single timeline clusters. The cap is a post-pass: effective keep-rate = max(curve, cap).
- [x] **CULL-03**: The cull curve is data-driven (config file with `{max_distance_seconds, keep_every}` tiers) so the user tunes it without code changes.
- [x] **CULL-04**: Culled images are deleted (hard-delete, frees disk space).
- [x] **CULL-05**: The compactor never deletes an event's only image, never deletes boundary images (first/last), and only touches files matching `EVENT_FILENAME_RE`.

### Cat Identification & Naming (IDENTIFY)

- [x] **IDENT-01**: The compactor identifies individual cats by name using the qwencritter25 Ollama vision model and a user-provided identification prompt.
- [x] **IDENT-02**: Naming applies to cats only (events whose normalized label is "cat"); opossum/"bad animals" are culled but never given a real name.
- [x] **IDENT-03**: Multi-probe naming: 3 probe images per cat event are sent to the LLM; a 2/3 majority name wins and is recorded; inconsistent results (no 2/3 agreement) are recorded as `CAT (UnNamed)`.
- [x] **IDENT-04**: All images in a named event are renamed to `<datetime> <species> (<name>).jpg` where `<datetime>` preserves the `YYYYMMDD_HH_MM_SS` prefix byte-for-byte.
- [x] **IDENT-05**: LLM-returned names are sanitized for Windows filename legality (illegal chars, trailing dots/spaces, inner parentheses).

### Idempotency (filename-as-state)

- [x] **IDEM-01**: The compactor only takes action on events whose label has NO parentheses (uncompacted). Once an event has a parenthetical marker, the compactor never touches it again.
- [x] **IDEM-02**: After compacting, every event gets a parenthetical marker — named cats get `(name)`, all other species get `(No Name)` — so the filename itself is the durable record that the event has been compacted.
- [x] **IDEM-03**: The parentheses marker is the single idempotency mechanism; no separate state store (SQLite/manifest) is required.

### Web-App Compatibility (WEB-COMPAT)

- [x] **WEB-01**: MonitorAppweb supports the renamed `<species> (<name>)` format alongside the existing `<species>` format (additive change; existing behavior preserved).
- [x] **WEB-02**: The web app's display renders the full label (e.g. `CAT (WHISKERS)`) for renamed events.

### Prompt Testing (PROMPT-TEST)

- [x] **TEST-01**: The identification prompt is a standalone text file usable by both the compactor and the existing ollama-batcher/quickvalidator.
- [x] **TEST-02**: A way exists to run the identification prompt against a test set of event images (via quickvalidator/ollama-batcher) to validate it functions as desired.

### Operational Safety

- [x] **SAFE-01**: Dry-run mode is available (reports what would be culled/renamed without modifying files).
- [x] **SAFE-02**: The compactor produces a structured end-of-run report (events processed, images culled, events named, errors).
- [x] **SAFE-04**: The compactor skips in-progress events (events whose newest image is younger than a settling threshold) to avoid racing the detector.

### Configuration

- [x] **CONF-01**: The events directory is config-driven (`--events-dir`), not hardcoded.
- [x] **CONF-02**: The Ollama endpoint is config-driven, defaulting to the networked host (192.168.1.186:11434 per newdetector's system.json).
- [x] **CONF-03**: The cull tier curve, settling threshold, and probe count are config-driven.

## v2 Requirements

Deferred to future release. Tracked but not in current roadmap.

### Operational

- **OPS-01**: Automatic Task Scheduler registration (user sets up manually in v1).
- **OPS-02**: Live-data conflict handling (compactor running while detector captures / web app displays).
- **OPS-03**: Quarantine mode (move culled images to a quarantine folder before purge).
- **OPS-04**: Machine-readable cat roster (`cats.json`) for name consistency.
- **OPS-05**: Opossum naming (species-agnostic naming pipeline, config-gated).
- **SAFE-03**: Lock file to prevent overlapping runs. (Dropped from v1 per user direction — Task Scheduler manages overlapping runs; revisit only if the compactor is ever run outside Task Scheduler.)

## Out of Scope

Explicitly excluded. Documented to prevent scope creep.

| Feature | Reason |
|---------|--------|
| Continuous / daemon operation | The compactor is run periodically by design; a daemon would conflict with the detector and web app. |
| Live-data conflict handling | Deferred to a later phase per user direction; v1 uses a settling filter as the guard. |
| Opossum / "bad animal" naming | Naming applies to cats only; other animals are culled and marked `(No Name)`. |
| Reimplementing the grouping algorithm | Violates the core value (identical range semantics by construction); the compactor imports MonitorAppweb's logic. |
| Hardcoding the 120s gap | The gap must track the web app's `EVENT_GAP_SECONDS` constant automatically. |
| Automatic Task Scheduler registration | User sets up the scheduled task manually in v1. |
| Cloud LLM | Local Ollama only (qwencritter25); no cost barrier, no data leaves the LAN. |
| Lock file for overlapping runs | Task Scheduler manages overlapping runs; the compactor does not need its own lock file in v1. |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| GROUP-01 | Phase 1 | Complete |
| GROUP-02 | Phase 1 | Complete |
| GROUP-03 | Phase 1 | Complete |
| CULL-01 | Phase 2 | Complete |
| CULL-02 | Phase 2 | Complete |
| CULL-03 | Phase 2 | Complete |
| CULL-04 | Phase 2 | Complete |
| CULL-05 | Phase 2 | Complete |
| IDENT-01 | Phase 2 | Complete |
| IDENT-02 | Phase 2 | Complete |
| IDENT-03 | Phase 2 | Complete |
| IDENT-04 | Phase 2 | Complete |
| IDENT-05 | Phase 2 | Complete |
| IDEM-01 | Phase 2 | Complete |
| IDEM-02 | Phase 2 | Complete |
| IDEM-03 | Phase 2 | Complete |
| WEB-01 | Phase 3 | Complete |
| WEB-02 | Phase 3 | Complete |
| TEST-01 | Phase 3 | Complete |
| TEST-02 | Phase 3 | Complete |
| SAFE-01 | Phase 1 | Complete |
| SAFE-02 | Phase 1 | Complete |
| SAFE-04 | Phase 1 | Complete |
| CONF-01 | Phase 1 | Complete |
| CONF-02 | Phase 1 | Complete |
| CONF-03 | Phase 1 | Complete |

**Coverage:**
- v1 requirements: 26 total
- Mapped to phases: 26
- Unmapped: 0 ✓

---
*Requirements defined: 2026-12-17*
*Last updated: 2026-12-17 after roadmap revision (unified naming+culling into atomic event pipeline; SAFE-03 moved to v2)*
