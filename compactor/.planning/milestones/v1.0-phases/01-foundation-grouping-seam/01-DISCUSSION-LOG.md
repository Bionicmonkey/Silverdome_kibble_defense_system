# Phase 1: Foundation & Grouping Seam - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-17
**Phase:** 1-Foundation & Grouping Seam
**Areas discussed:** Grouping seam import, Events dir target, Settling threshold, Run report format, Config format, MonitorAppweb align

---

## Grouping seam import

| Option | Description | Selected |
|--------|-------------|----------|
| Extract grouping.py | Create a clean MonitorApp/grouping.py; app.py re-exports it. Compactor imports the pure module — no Flask, no import-time side effects. | ✓ |
| Import app.py directly | Compactor imports MonitorApp.app behind an adapter. Zero MonitorAppweb change, but pulls Flask + triggers config.py import-time side effects. | |
| You decide | Claude picks. | |

**User's choice:** Extract grouping.py
**Notes:** The grouping logic currently lives in `MonitorApp/app.py` (Flask app), not a `grouping.py`. Project CLAUDE.md describes `grouping.py` as if it exists; Phase 1 creates it.

| Option | Description | Selected |
|--------|-------------|----------|
| Editable install | pip install -e ../MonitorAppweb; compactor pyproject declares MonitorApp as a file dep. MonitorAppweb pyproject must gain Flask. | ✓ |
| sys.path insertion | Insert MonitorAppweb onto sys.path. Zero packaging change; fragile across machines. | |
| You decide | Claude picks. | |

**User's choice:** Editable install

---

## Events dir target

| Option | Description | Selected |
|--------|-------------|----------|
| E:\events (live) | Live detector output (6,183) as source of truth. | |
| C:\AnimalDetectorRoot\events | Validation copy (6,183) as default. | |
| No default — always specify | Config-driven, no hardcoded default. | |
| You decide | Claude picks. | |

**User's choice:** (freeform) "the config file should be definitive. none of the directories i provided are the live directory, it lives on the production machine. use c:\animaldetectorroot\events as the test folder to run the process on, use e:\events as the saved copy to refresh c: to do another round of testing. c:\altcode\animaldetector\events is legacy from when the code used to run on this machine and may not be up to date in terms of file naming and should not be used."
**Notes:** Config file is definitive (CONF-01). Test folder = C:\AnimalDetectorRoot\events; refresh source = E:\events; C:\altcode\... is legacy/unused; live dir is on the production machine.

| Option | Description | Selected |
|--------|-------------|----------|
| Align it for testing | Update MonitorAppweb's config to point at the test folder so web app + compactor agree for parity verification. | ✓ |
| Leave MonitorAppweb alone | Don't touch it in Phase 1; verify parity structurally. | |
| You decide | Claude picks. | |

**User's choice:** Align it for testing

---

## Settling threshold

| Option | Description | Selected |
|--------|-------------|----------|
| Newest-image age | Skip if (run_time − newest image timestamp) < threshold. SAFE-04's literal wording. | ✓ |
| Event span | Skip if event duration (first→last) below a threshold. | |
| You decide | Claude picks. | |

**User's choice:** Newest-image age

| Option | Description | Selected |
|--------|-------------|----------|
| 240s (4 min) | ~40 images of quiet at ~6s cadence. | |
| 300s (5 min) | Matches median event span (~4.7 min). | |
| 600s (10 min) | Very conservative. | |
| You decide | Claude picks. | |

**User's choice:** (freeform) "actually on reflection 3x the defined (currently) 120s gap seems better - so if the 120s becomes 200 we dont accidentally have a conflict"
**Notes:** User reversed the earlier "absolute seconds" pick. Threshold = 3× EVENT_GAP_SECONDS (currently 360s), derived from the imported gap constant so it tracks automatically if the gap changes.

---

## Run report format

| Option | Description | Selected |
|--------|-------------|----------|
| Console + JSONL audit | Human-readable stdout + append-only JSONL audit log. | |
| Console only | Just stdout; no file. | ✓ |
| JSON file only | Machine-readable file only. | |
| You decide | Claude picks. | |

**User's choice:** Console only

| Option | Description | Selected |
|--------|-------------|----------|
| Per-event + cull list | Per-event summary + specific filenames culled. | |
| Per-event summary | Counts per event (kept/culled/errors), not filenames. | ✓ |
| You decide | Claude picks. | |

**User's choice:** Per-event summary
**Notes:** User clarified that success criterion 1's "exactly which images would be culled per event" means the precise **count** per event, not individual filenames.

---

## Config format

| Option | Description | Selected |
|--------|-------------|----------|
| JSON | Matches ecosystem (newdetector system.json/animals.json) + project CLAUDE.md. | ✓ |
| TOML | stdlib tomllib (3.11); diverges from ecosystem convention. | |
| You decide | Claude picks. | |

**User's choice:** JSON
**Notes:** Resolves the research-docs disagreement (STACK.md said JSON, ARCHITECTURE.md said TOML).

---

## MonitorAppweb align

| Option | Description | Selected |
|--------|-------------|----------|
| Config-driven | Make MonitorAppweb's events dir configurable (env var / config file). Cleaner but bigger change. | |
| Hardcode the path | Change MonitorAppweb's config.py EVENTS_DIR to C:\AnimalDetectorRoot\events. Minimal change. | ✓ |
| You decide | Claude picks. | |

**User's choice:** Hardcode the path
**Notes:** Accepted trade-off: re-introduces a hardcoded path in the sibling project; C3 drift risk if the tree moves.

---

## Claude's Discretion

No gray area was deferred to Claude — every question received a concrete user choice. Items left for the planner/researcher (not user decisions): cull-curve boundary (Phase 1 computes the curve as a pure function for counts; Phase 2 adds deletion), parity-verification test design, and the Ollama endpoint default value (Phase 2/4).

## Deferred Ideas

- Ollama endpoint default value (localhost vs 192.168.1.186:11434) — Phase 2/4 decision; Phase 1 ships the config key only.
- No scope creep introduced — all decisions stayed within the Phase 1 boundary.