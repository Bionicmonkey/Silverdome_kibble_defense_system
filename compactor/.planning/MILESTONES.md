# Milestones

## v1.0 MVP (Shipped: 2026-12-18)

**Phases completed:** 3 phases, 8 plans, 27 tasks

**Key accomplishments:**
- The compactor's end-to-end vertical slice is proven on real data: JSON config -> MonitorAppweb's exact grouping (imported, never copied) -> pure cull curve -> dry-run console report, with a 6,183-file zero-modification manifest diff EMPTY and 92 events / 3,423 would-cull matching PROJECT.md statistics.
- Settling filter (SAFE-04), structured console report (SAFE-02), and the complete fail-fast config validation surface (CONF-02/03) — with the default settling threshold derived as 3x the imported EVENT_GAP_SECONDS (never a literal), proven on the real 6,183-file folder with 0 skipped and a zero-modification manifest diff EMPTY.
- Success criterion 2 is now verified evidence, not a claim: the compactor's grouping produces identical clusters to MonitorAppweb's timeline — proven structurally (same function objects), synthetically (exact cluster match), and on the real 6,183-file corpus (92 clusters, sum of event_count == file count, /api/events output a strict subset) — with the zero-modification guarantee locked as a permanent regression test and the CLI hardened to a clean 0/1/2 exit-code contract.
- Atomic per-event pass with rename-before-delete ordering, filename-as-state idempotency, and a pure gap-cap/guard cull contract — 40 new tests, 113 total passing.
- Ollama vision naming with a pure sanitizer, casefold majority vote (2-of-3, first-chronological casing), D-06 retry surface, and lazy client construction — 56 new tests, 170 total passing.
- Species derivation helper + /api/events species field + timeline/dashboard icon resolution — renamed events now display with correct icons while full labels and grouping remain byte-identical
- compactor/README.md with five-subsection Prompt development section — return contract, verified batcher invocation, TEST-01 wiring, test-folder guidance, and edge cases — all code-faithful (D-05) and smoke-proven

---
