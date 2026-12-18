# Phase 2: Atomic Event Pipeline - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-17
**Phase:** 02-Atomic Event Pipeline
**Areas discussed:** Atomicity & failure semantics, Ollama endpoint & down behavior, Named-event grouping semantics, Probe selection for naming

---

## Atomicity & failure semantics

| Option | Description | Selected |
|--------|-------------|----------|
| Rename first, then cull (Recommended) | Marking committed BEFORE deletion; cull failure after marking → marked-but-unculled, next run skips (conservative). Guarantees invariant with no rollback. | |
| Cull first, then rename | Matches roadmap's literal ordering; rename failure after cull → culled-but-unmarked → next run over-culls (pitfall C2). Risky. | |
| You decide | Claude picks safest ordering during planning. | |

**User's choice (free-text):** "determine name first (whether fixed (case of opossum), or through llm) then apply rename and cull in a single pass through the files. if the system stops mid execution, the un-culled would remain and not group to the culled and then the logic would be applied to the un-culled section and in theory if the llm is accurate it would eventually re-group after the 2nd pass completes."

**Notes:** User's ordering is name-first, then rename+cull in one pass. Convergence assumption recorded (each file culled once, then marked forever). Planner note added re: C2 surface (curve applied to the unmarked remainder's own boundaries on re-runs).

| Option | Description | Selected |
|--------|-------------|----------|
| Leave uncompacted, retry next run (Recommended) | Conservative; no data loss; event stays unmanaged until Ollama healthy. | |
| Mark as (UnNamed), freeze the event | Event gets marker, culled, never named again. Frees disk now, loses naming permanently. | |
| You decide | Claude picks during planning. | |

**User's choice (free-text):** "Make more than one attempt to hit the ollama server (e.g. 3 retries) but if they all fail, default to 'UnNamed' and apply the cull and rename thus forever losing the opportunity to name the event."

| Option | Description | Selected |
|--------|-------------|----------|
| Roll back renamed files, leave event uncompacted (Recommended) | Restore original names, log error, retry next run. No fragmentation. | |
| Leave partial, log the error | Event fragments in web app timeline. Simpler code. | |
| You decide | Claude picks during planning. | |

**User's choice:** Leave partial, log the error. (User accepts timeline fragmentation.)

| Option | Description | Selected |
|--------|-------------|----------|
| Yes — assert single cluster, alert if fragmented (Recommended) | Safety net against C3 fragmentation. | |
| No — trust the curve + 120s cap | Simpler, faster. | |
| You decide | Claude picks during planning. | |

**User's choice:** No — trust the curve + 120s cap.

---

## Ollama endpoint & down behavior

| Option | Description | Selected |
|--------|-------------|----------|
| http://192.168.1.186:11434 (LAN host) | Matches newdetector's system.json; ecosystem convention. | ✓ |
| http://localhost:11434 | If Ollama runs on the same machine. | |
| You decide | Claude picks during planning. | |

**User's choice:** http://192.168.1.186:11434 (LAN host).

| Option | Description | Selected |
|--------|-------------|----------|
| Connection/timeout errors only (Recommended) | Retry on network-level failures; garbage/empty response not retried → falls to majority vote. | ✓ |
| Connection errors, timeouts, AND empty/garbage responses | Retry on any failure. | |
| You decide | Claude picks during planning. | |

**User's choice:** Connection/timeout errors only.

| Option | Description | Selected |
|--------|-------------|----------|
| ollama Python package (pinned >=0.6,<0.7) | Official client, canonical. | ✓ |
| requests + raw POST /api/chat | Fallback per CLAUDE.md. | |
| You decide | Claude picks during planning. | |

**User's choice:** ollama Python package (pinned >=0.6,<0.7).

| Option | Description | Selected |
|--------|-------------|----------|
| User provides it; Phase 2 ships a template/placeholder | User maintains prompt + roster. | |
| Phase 2 ships a working default prompt | Works out of the box. | |
| You decide | Claude picks during planning. | |

**User's choice (free-text):** "user provides it. for the initial testing use a simple prompt 'Look at the cat in this picture - if it is organge return PUMPKIN only if gray return FLUFFY only. if there is no cat return NoName'"

**Notes:** Test prompt is a ternary classifier (orange→PUMPKIN, gray→FLUFFY, no cat→NoName). Recorded verbatim in CONTEXT.md `<specifics>`.

---

## Named-event grouping semantics

| Option | Description | Selected |
|--------|-------------|----------|
| Yes — named events are their own clusters (Recommended) | 'cat (MrWhiskers)' chains only with same-name images. Each named cat is its own timeline entry. | ✓ |
| No — keep grouping by species | Named events chain with unnamed 'cat'; name is display-only. Requires Phase 3 parse. | |
| You decide | Claude picks during planning. | |

**User's choice:** Yes — named events are their own clusters.

| Option | Description | Selected |
|--------|-------------|----------|
| Uppercase the name | Matches WEB-02 example 'CAT (WHISKERS)'. | |
| Preserve the LLM's casing | Whatever the model returns. | ✓ |
| You decide | Claude picks during planning. | |

**User's choice:** Preserve the LLM's casing. (Flagged risk: inconsistent casing could split one cat into two clusters under strict label equality.)

| Option | Description | Selected |
|--------|-------------|----------|
| Keep distinct (Recommended) | '(UnNamed)' = cat failed identification; '(No Name)' = species never named. | ✓ |
| Unify to one marker | Single marker for all unnamed events. | |
| You decide | Claude picks during planning. | |

**User's choice:** Keep distinct.

---

## Probe selection for naming

| Option | Description | Selected |
|--------|-------------|----------|
| First / middle / last (Recommended) | Deterministic; temporal spread. | |
| Evenly spaced | Distribute probes across the event. | |
| Random sample | Non-deterministic. | |
| You decide | Claude picks during planning. | |

**User's choice (free-text):** "evenly spaced within the event but dont choose the outliers (1st 3 or 4 images or last 3 or 4) if possible because as the cat approaches and leaves they are smaller and harder to see details, we want the cat to get to the porch and be fully visible for this purpose"

**Notes:** Evenly spaced, excluding outlier ends (~3–4 first/last) when the event is large enough. Exact margin is a planner detail.

| Option | Description | Selected |
|--------|-------------|----------|
| Send all available, adjust the vote (Recommended) | 2-image event → 2 probes, 2/2 agreement. Graceful degradation. | ✓ |
| Skip naming, mark (UnNamed) | Events with < probe_count images never named. | |
| You decide | Claude picks during planning. | |

**User's choice:** Send all available, adjust the vote.

---

## Claude's Discretion

No gray area was deferred to Claude as "you decide" — every question received a concrete user choice. Implementation details left for the planner/researcher (recorded in CONTEXT.md "Claude's Discretion"): exact outlier margin, majority-vote agreement rules, what counts as a "cat" label, `--apply` flag design, name sanitization, rename mechanism (`Path.replace()` + bounded retry).

## Deferred Ideas

None — the discussion stayed within the Phase 2 boundary. No scope creep was introduced.