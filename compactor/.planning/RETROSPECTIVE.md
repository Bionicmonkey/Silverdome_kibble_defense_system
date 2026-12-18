# Project Retrospective

*A living document updated after each milestone. Lessons feed forward into future planning.*

## Milestone: v1.0 — MVP

**Shipped:** 2026-12-18
**Phases:** 3 | **Plans:** 8 | **Tasks:** 27

### What Was Built
- Grouping seam: compactor imports MonitorAppweb's exact grouping logic (never copied) — identical clusters proven on the real 6,183-file corpus (92 clusters, 0 fragmentation)
- Atomic event pipeline: identify → name → cull → rename in one pass per event; 2,767 renamed / 3,416 culled in one user-approved apply run, 0 errors, every destructive op audited (JSONL)
- Cat naming via qwencritter25 (Ollama vision): 3-probe 2/3 majority vote, sanitized names — PUMPKIN 709 / FLUFFY 1391 / UnNamed 41
- Web compatibility: additive `species` field on /api/events; timeline + dashboard icons/highlights resolve from species; full-label render and grouping byte-identical
- Prompt-testing workflow: code-faithful README (return contract, verified batcher invocation, TEST-01 wiring) + smoke-proven ollama-batcher invocation

### What Worked
- Risk-ordered phase design: nothing destructive shipped before the grouping seam + safety rails (dry-run, settling filter) existed — the seam was proven on real data before any mutation
- Real-data validation gates: zero-modification manifest diffs, regression locks, and live apply runs turned "should work" into verified evidence at every phase
- Filename-as-state idempotency: the parentheses marker removed the need for any state store; second run is a complete no-op
- Hermetic test fixtures mirroring MonitorAppweb's conventions kept the test suite fast and reliable (170+ tests by phase 2 end)

### What Was Inefficient
- The 03-01 executor halted on a worktree-isolation conflict (agent definition `isolation: worktree` vs project `use_worktrees=false`), burning an orchestrator decision cycle before re-scoping
- Phase 1's verification went stale when phases 2-3 modified its covered files — expected in a monorepo, but it surfaced only at milestone-close readiness and needed an override decision
- The audit-open CLI writer cannot acknowledge GFM table rows in deferred-items.md; converting the table to per-item entries was manual surgery

### Patterns Established
- Import-don't-reimplement for shared semantics (grouping seam) — identical by construction, zero drift
- Code-faithful documentation: every claim in README/plan cites its source lines (D-05 pattern)
- Copy-only workflow for source data; destructive ops are append-only audited
- Deferred items live in per-phase `deferred-items.md` with explicit status fields, surfaced by the milestone-close audit

### Key Lessons
1. Prove the risky seam on real data BEFORE building destructive machinery on top — the dry-run-first ordering caught nothing broken but made every later phase safe by construction.
2. Filename-as-state beats a state store when the marker is written atomically with the mutation — no interim window, no sync bugs, second run is a no-op.
3. Stale verification is a monorepo tax: later phases modifying earlier phases' covered files invalidate earlier reports; budget an override decision (or re-verify) at milestone close.
4. GFM tables in machine-read planning artifacts (deferred-items.md) defeat CLI writers that anchor on bullet spans — prefer per-item entries with `status:` fields.

### Cost Observations
- Model mix: local qwen4 (self-hosted Ollama) throughout — no cloud model spend
- Sessions: ~6 across the milestone (phases 1-3 planning/execution + verify/close)
- Notable: ~10x cloud-model durations expected and observed; context management (66%+ by milestone close) was the binding constraint, not compute

---

## Cross-Milestone Trends

### Process Evolution

| Milestone | Sessions | Phases | Key Change |
|-----------|----------|--------|------------|
| v1.0 | ~6 | 3 | Initial milestone — risk-ordered phases, real-data gates, filename-as-state |

### Cumulative Quality

| Milestone | Tests | Coverage | Zero-Dep Additions |
|-----------|-------|----------|--------------------|
| v1.0 | 170+ (phase-2 end) + 13 (phase-3 species suite) | must-have verified per phase | 0 runtime deps added (pure stdlib + pinned MonitorAppweb deps) |

### Top Lessons (Verified Across Milestones)

1. Prove shared-semantics seams on real data before building on them (v1.0 phases 1-2).
2. Atomic marker-with-mutation idempotency eliminates state-store sync classes of bug (v1.0 phase 2).