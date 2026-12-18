# Phase 3: Web Compatibility & Prompt Testing - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-17
**Phase:** 3-Web Compatibility & Prompt Testing
**Areas discussed:** Web display scope, Prompt-test harness (TEST-02)

---

## Web display scope

| Option | Description | Selected |
|--------|-------------|----------|
| Fix matching, keep full label (Recommended) | Make icon + highlight logic recognize the species prefix before the parenthesis. Label display stays as-is. Smallest additive change. | |
| Split species and name display | Parse the label on `(` in the display layer and render species + name separately (badge/subtitle). More template work, new visual pattern. | |
| Verify only | Confirm current rendering is acceptable as-is; ship no code change. Risk: named cats get the generic icon. | |

**User's choice:** Freeform — *"if the logic for grouping and displaying is unhurt by the changes then leave this capability alone - however we have to be sure that finding the right icon (cat vs opossum) and display behaviours work to show both species and name correctly"* (effectively the recommended minimal-fix option, with an explicit no-regression constraint).
**Notes:** Scouting established the timeline already renders the full label via `entry.animal.toUpperCase()`; the visible gap is icon/highlight matching on parenthetical labels.

| Option | Description | Selected |
|--------|-------------|----------|
| Server-side helper + pytest (Recommended) | Species extraction as a pure Python function server-side, exposed to templates; pytest regression covers grouping parity + legacy labels. | ✓ |
| JS-only fix + manual browser check | Patch getAnimalIcon in both templates; verify manually in a browser. No automated proof. | |
| Both: pytest for API/grouping + manual for icons | Automated server-side regression; manual check only for icon rendering. | |

**User's choice:** Server-side helper + pytest (Recommended).
**Notes:** Chosen for automated certainty that "unhurt" holds; both templates duplicate getAnimalIcon(), so a server-side source of truth fixes both.

---

## Prompt-test harness (TEST-02)

| Option | Description | Selected |
|--------|-------------|----------|
| Runner script wrapping batcher (Recommended) | Script assembles test folder, reads identify_prompt.txt, invokes existing ollama-batcher.exe, collects results. Zero C# changes. | |
| Add --prompt-file to the C# batcher | Small Program.cs change + runner script. Cleaner plumbing but modifies the C# tool. | |
| Documented manual workflow only | README describing copy-images-and-run-the-bat by hand. No new code. | |

**User's choice:** Freeform — *"based on the totality of the plans i think the quick validator will work as it is to allow me to develop the name identification prompt. i just need to know the application expectations of the return such as 'return just one word containing the name'"* — i.e. no new harness; the deliverable is the documented return-contract.
**Notes:** Orchestrator then read `compactor/identify.py` + `compactor/naming.py` to ground the contract in actual pipeline behavior (whole-response-is-the-name, casefold vote, NoName sentinel, sanitize limits, 64-char cap).

| Option | Description | Selected |
|--------|-------------|----------|
| Name only, spaces allowed (Recommended) | Prompt requires ONLY the cat's name (one or more words, e.g. 'Mr Whiskers'); 'NoName' if no cat. Matches sanitize_name + majority_vote. | ✓ |
| Strictly one word | Single word, no spaces. Simplest vote consistency but forces 'MrWhiskers'-style names. | |
| You decide (planner writes it) | Record contract requirements; planner drafts exact wording. | |

**User's choice:** Name only, spaces allowed (Recommended).
**Notes:** Spaces are legal and preserved by sanitize_name (no hyphenation — deliberate D-10 fidelity deviation); casing/whitespace variance does not split votes (casefold + collapse), but differing wordings do.

| Option | Description | Selected |
|--------|-------------|----------|
| Standalone doc in compactor repo (Recommended) | e.g. compactor/PROMPT-CONTRACT.md with contract + test-folder assembly + correct batcher invocation. | |
| Section in a compactor README | Create/extend compactor/README.md with a 'Prompt development' section holding the same content. | ✓ |
| CONTEXT.md only — planner decides | Record decisions in CONTEXT.md; planner chooses doc home. | |

**User's choice:** Section in a compactor README.
**Notes:** Existing quickvalidator*.bat files point at stale `C:\code\quickvalidator\...` paths; the README documents the correct invocation without changing the C# tool or the .bat files. This also closes TEST-01 (identify_prompt.txt already standalone; README shows how to feed both tools).

---

## Claude's Discretion

- Species helper home/name and API exposure shape (additive either way).
- Highlight-logic treatment of parenthetical labels (same species helper; legacy behavior preserved).
- README structure/wording; suggested test-folder size guidance.
- Mapping TEST-01 → identify_prompt.txt + README section in the plan's requirements coverage.

## Deferred Ideas

- **Rename-target collision F1** (239 files, opossum/opossum_consensus duplicate prefixes) — STATE.md flags a Phase 3+ decision; not a WEB/PROMPT-TEST requirement; user did not pull it in. Recorded, not fixed.
- **Real cat-name roster prompt** — OPS-04, v2. Phase 3 establishes workflow + contract only.