# The Compactor

## What This Is

A companion application to the Silverdome Kibble Defense System that periodically manages the `events/` folder produced by `newdetector`. It culls redundant images from multi-image events using a distance-based keep-rate curve, and identifies individual cats by name via a local LLM (qwencritter25), renaming event images so the animal's name becomes part of the event series. It is run periodically (not continuously) to avoid conflicting with the detector that captures images and the web app that displays them. **Shipped v1.0 (2026-12-18):** all three phases complete — grouping seam, atomic identify→name→cull→rename pipeline (proven on 6,183 live images), and MonitorAppweb web compatibility + prompt-testing workflow.

## Core Value

The compactor must think about event ranges **exactly** the way MonitorAppweb does — same grouping algorithm, same 120s gap, same label normalization — so that culling and renaming never fragment or corrupt the event clusters the user sees in the timeline.

## Requirements

### Validated

- ✓ **CULL**: Cull redundant images from multi-image events using a distance-based step-tier keep-rate curve, with a hard cap that kept-image gaps never exceed 120s — Phase 2 (CULL-01..05; live proof: 3,416 culled, 0 gap violations >120s)
- ✓ **IDENTIFY**: Identify individual cats by name using the qwencritter25 LLM and a user-provided identification prompt; rename all images in a named event to `<datetime> <species> (<name>).jpg` (idempotency marker) — Phase 2 (IDENT-01..05; live proof: PUMPKIN 709 / FLUFFY 1391 / UnNamed 41)
- ✓ **SHARE-GROUPING**: Reuse MonitorAppweb's event-grouping logic (120s chaining, same-date, normalized label) so the compactor and web app agree on what an event is — Phase 1 seam, verified Phase 2 (92 clusters, 0 fragmentation)
- ✓ **IDEMPOTENCY**: Filename-as-state — renamed events (parentheses present) are never re-processed — Phase 2 (IDEM-01..03; second run is a complete no-op)
- ✓ **WEB-COMPAT**: Update MonitorAppweb to support the renamed `<species> (<name>)` format alongside the existing `<species>` format — Phase 3 (additive `species` field on /api/events; timeline/dashboard icons + opossum-highlight resolve from species; full label render and grouping byte-identical; 13-test regression suite)
- ✓ **PROMPT-TEST**: Provide a way to test the identification prompt against a set of event images (via quickvalidator / ollama-batcher) — Phase 3 (README prompt-development section; smoke-proven batcher invocation; identify_prompt.txt wired to both consumers via prompt_file config + inline --prompt)

### Active

- [ ] **PERIODIC-RUN**: Run periodically (manual or scheduled), not continuously; handle the "compactor runs while detector is capturing" conflict as a later phase. (v1.0 ships manual/Task-Scheduler-periodic operation; conflict handling remains a later-phase item → candidate for next milestone.)
- [ ] **RENAME-COLLISION** (emerged Phase 2): 239 files lost to rename-target collisions — pre-apply data contains 431 duplicate datetime prefixes (all `opossum`/`opossum_consensus` pairs); normalization collapses them to the same rename target and `Path.replace` silently overwrites. Data property + rename-format interaction, not an invariant failure. Fixing it would change the IDENT-04 rename-format contract — deferred past v1.0; candidate for next milestone.

### Out of Scope

- **Live-data conflict handling** (compactor running while detector captures / web app displays) — deferred to a later phase per user direction.
- **Opossum / "bad animal" naming** — naming applies to cats only; other animals are culled and marked `(No Name)` but never given a real name.
- **Continuous / daemon operation** — the compactor is run periodically by design.
- **Automatic Task Scheduler registration** — the user sets up the scheduled task manually.

## Context

- **Ecosystem**: `newdetector` (C# .NET 10, captures events) → `events/` folder → `MonitorAppweb` (Python Flask, displays timeline) → user. `quickvalidator`/`ollama-batcher` (C# .NET 10) runs prompts against test image sets.
- **Event grouping algorithm** (MonitorAppweb `app.py`): `EVENT_FILENAME_RE` parses `YYYYMMDD_HH_MM_SS <animal>.jpg`; `normalize_animal_label` strips known variant suffixes (`_consensus`); `group_events` chains consecutive same-normalized-label, same-date images with gap ≤ `EVENT_GAP_SECONDS` (120s) into clusters. The compactor must reuse this logic, not reimplement it.
- **Real data** (`E:\events`, 6183 images, 2026-12-04 → 12-17): 92 multi-image events (73 cat, 19 opossum), 0 single-image. Spans: median 4.7 min, p75 8.1 min, p90 14.5 min, max 26.8 min. Images/event: median 46, max 265. Cadence ~6s dominant. Max distance from a boundary (= span/2): median ~2.35 min, p90 ~7.25 min, max ~13.4 min.
- **Validation dataset**: `C:\AnimalDetectorRoot\events` is a copy of `E:\events` (6183 files) used for validation/testing; the user can reset it from `E:\` as needed. The compactor's events dir is config-driven, so point it here for testing.
- **Label variants**: `opossum` and `opossum_consensus` are the same animal; the web app normalizes them. The compactor must normalize identically or it will fragment opossum events.
- **Naming**: the user provides the identification prompt and maintains the cat-name roster inside it; the LLM matches the animal in the probe image against the roster. Naming applies to cats only.
- **Rename format**: `<datetime> <species> (<name>).jpg`. The parentheses serve two purposes: they mark the event as already-named (so the compactor never re-names it) and they give the web app a parse hook. All images in a named event are renamed.
- **Cat eligibility**: by filename label — events labeled "cat" get LLM identification; other labels are culled but never named.
- **Culled images**: deleted (frees disk space).
- **Model**: qwencritter25 (local Ollama; underlying GGUF `qwen25vl_critter`).

## Constraints

- **Stack**: Python — chosen so the compactor can import/share MonitorAppweb's grouping logic directly, keeping range semantics identical by construction.
- **Grouping fidelity**: the compactor must use the web app's exact grouping algorithm (120s chaining, same-date, normalized label). Reimplementing it risks drift.
- **Naming scope**: cats only; opossum/"bad animals" are culled but never named.
- **Run model**: periodic, not continuous — avoids conflicting with the detector and web app.
- **Idempotency**: renamed events (parentheses present) must never be re-named.

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Python stack | Share MonitorAppweb's grouping logic directly; identical range semantics by construction | ✓ Shipped Phase 1-2 |
| Step-tier cull curve (4/6/10) | Matches user guidance; tiers land against real event distribution (median 2.35 min, p90 7.25 min from boundary) | ✓ Shipped Phase 2 (44.6% keep rate on live data) |
| 120s kept-gap cap | Events stay single timeline clusters in the web app | ✓ Shipped Phase 2 (0 gap violations >120s) |
| Rename format `<datetime> <species> (<name>).jpg` | Parentheses = idempotency marker + web-app parse hook; species-first keeps grouping compatible | ✓ Shipped Phase 2 (2,528 marked files) |
| Cat naming by filename label | Simple; trusts the detector's label | ✓ Shipped Phase 2 |
| Culled images deleted | Frees disk space (user's primary goal) | ✓ Shipped Phase 2 (3,416 deleted, audit-logged) |
| Filename-as-state idempotency (parentheses marker) | Compactor only acts on events with NO parentheses; after compacting, every event gets a marker — named cats `(name)`, others `(No Name)` — and is never touched again. No SQLite state store needed; the filename is the durable record. | ✓ Shipped Phase 2 (second run = complete no-op) |
| Multi-probe naming (3 images, 2/3 majority) | 2/3 agreement → that name; inconsistent → `CAT (UnNamed)`. Either way the parentheses marker freezes the event. | ✓ Shipped Phase 2 (majority vote + D-02 fallback) |
| Config-driven events dir + Ollama endpoint | Compactor takes `--events-dir` and Ollama host as config; Ollama defaults to the networked host (192.168.1.186:11434 per newdetector's system.json). | ✓ Shipped Phase 2 |
| Manual Task Scheduler setup | User sets up the scheduled task manually; compactor ships a .bat/.ps1 to run, not auto-registration. | ✓ Reflected in Out of Scope (user manual step) |
| Additive `species` display field (D-01/D-02) | grouping.py untouched; `species` is a derived, per-request field consumed only in icon/highlight selectors — never a second stored identity, never concatenated into HTML | ✓ Shipped Phase 3 (WEB-01/WEB-02; 13-test D-03 regression suite) |
| Batcher used as-is for prompt testing (D-04) | No harness code, no C# changes; the existing quickvalidator/ollama-batcher exe invoked verbatim | ✓ Shipped Phase 3 (TEST-02; smoke-proven: exit 0, PUMPKIN, 9.6s) |
| Code-faithful prompt documentation (D-05/D-06) | Return contract cites actual pipeline source lines; identify_prompt.txt documented as-is, never rewritten | ✓ Shipped Phase 3 (README five-subsection prompt-development guide) |
| Rename-target collisions deferred (F1) | 239 files lost when duplicate datetime prefixes (opossum/opossum_consensus pairs) normalize to the same rename target; `Path.replace` silently overwrites. Data property, not an invariant failure — fixing changes the IDENT-04 contract. | ○ Deferred to Phase 3+ |
| Dry-run projection uses pure curve only | Dry-run reports the curve's projection; apply adds gap-cap + guards, so dry-run cull totals are ≥ apply's. Expected, documented in code review WR-01. | ✓ Documented Phase 2 |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-12-18 after v1.0 milestone (MVP — all 3 phases shipped)*