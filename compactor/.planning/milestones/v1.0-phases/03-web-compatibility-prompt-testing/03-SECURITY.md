---
phase: "03"
slug: "web-compatibility-prompt-testing"
status: verified
# threats_open = count of OPEN threats at or above workflow.security_block_on severity (the blocking gate)
threats_open: 0
asvs_level: 1
created: "2026-12-18"
---

# Phase 03 — Security

> Per-phase security contract: threat register, accepted risks, and audit trail.

---

## Trust Boundaries

| Boundary | Description | Data Crossing |
|----------|-------------|---------------|
| events-folder filenames -> /api/events JSON -> browser innerHTML | Labels derived from on-disk filenames (written by the detector and the compactor on the LAN host) cross into the web app's HTML rendering. Pre-existing boundary — this phase adds one derived field to it. | Filename-derived animal labels (low sensitivity; local LAN data) |
| server-side species derivation -> template JS | The new `species` field is consumed by icon/highlight-selection JavaScript in both templates. | Derived species string (pure function of the label) |
| prompt-development workflow -> source events folder | The workflow touches `C:\AnimalDetectorRoot\events` (the user's only on-disk copy of the test data; `E:\events` is the saved refresh copy). The risk is accidental mutation of source images. | User's test images (copy-only; never mutated) |
| batcher -> local Ollama | Event images are base64-encoded and sent to `http://127.0.0.1:11434` — localhost only; no data leaves the machine (same trust class as the Phase 2 compactor identify path). | Base64 image payloads (localhost only) |

---

## Threat Register

| Threat ID | Category | Component | Severity | Disposition | Mitigation | Status |
|-----------|----------|-----------|----------|-------------|------------|--------|
| T-03-01 | Tampering | /api/events `species` field + timeline/dashboard innerHTML render | low | mitigate | `species` is consumed ONLY in selector contexts — regex tests (`/opossum/`), `getAnimalIcon` (returns a static emoji from a fixed table), and a static highlight class string — and is never concatenated into HTML. The only rendered value stays `entry.animal` / `lastAnimal.animal` on the pre-existing, unchanged render path (timeline.html:592-604, dashboard.html:283-289). `species.py` is pure stdlib string parsing with zero imports. Win32 filenames cannot carry HTML metacharacters beyond `&`/`'` already present in `animal`. Escaping posture unchanged by design (D-01 additive-only); full XSS hardening of the pre-existing innerHTML concatenation is a separate concern outside this phase. | closed |
| T-03-02 | Tampering | prompt-testing workflow vs the source events folder | low | mitigate | Copy-only workflow: the README states the rule explicitly (README.md "Assembling a test folder" — never move, rename, or delete in the source events folder); the batcher opens inputs read-only and writes only to its results dir (Program.cs contains no Delete/Move/Rename calls — verified); the smoke gate copies (never moves); `E:\events` holds a saved copy as a second line of defense (Phase 1 D-04 topology); live production data resides on a different machine. | closed |
| T-03-SC | Tampering | package installs | low | accept | No package-manager installs in this phase — no new dependencies; `extract_species` is pure stdlib string parsing with zero imports and MonitorAppweb's dependency set is unchanged (no dependency manifest touched by any phase-03 commit). | closed |

*Status: open · closed · open — below high threshold (non-blocking)*
*Severity: critical > high > medium > low — only open threats at or above workflow.security_block_on count toward threats_open*
*Disposition: mitigate (implementation required) · accept (documented risk) · transfer (third-party)*

---

## Accepted Risks Log

| Risk ID | Threat Ref | Rationale | Accepted By | Date |
|---------|------------|-----------|-------------|------|
| R-03-SC | T-03-SC | No package-manager installs in this phase; the phase is documentation plus one existing exe invoked as-is (D-04). No new dependencies introduced. | Phase 03 plan threat register (03-01-PLAN.md, 03-02-PLAN.md) | 2026-12-18 |

*Accepted risks do not resurface in future audit runs.*

---

## Security Audit Trail

| Audit Date | Threats Total | Closed | Open | Run By |
|------------|---------------|--------|------|--------|
| 2026-12-18 | 3 | 3 | 0 | Claude (gsd-secure-phase, ASVS L1, State B run-from-artifacts) |

---

## Sign-Off

- [x] All threats have a disposition (mitigate / accept / transfer)
- [x] Accepted risks documented in Accepted Risks Log
- [x] `threats_open: 0` confirmed
- [x] `status: verified` set in frontmatter

**Approval:** verified 2026-12-18