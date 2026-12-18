---
phase: 03
review: 03-REVIEW.md
titles: json
findings:
  - id: WR-01
    severity: warning
    disposition: open
    title: "README misstates the vote threshold basis — \"probes_sent\" vs. responses actually received"
  - id: WR-02
    severity: warning
    disposition: open
    title: "Stored XSS vector — event `animal` label interpolated into innerHTML unescaped (pre-existing; phase touched adjacent lines)"
  - id: WR-03
    severity: warning
    disposition: open
    title: "Timeline auto-refresh diff is keyed on non-unique/missing ids — same-date events and arm actions never re-render (pre-existing)"
  - id: WR-04
    severity: warning
    disposition: open
    title: "Poll \"restore viewer\" path actually CLOSES the expanded viewer; bare-date toggle branch is dead code (pre-existing)"
  - id: IN-01
    severity: info
    disposition: open
    title: "`getAnimalIcon` duplicated and diverged across templates; unreachable opossum branch; wrong comment"
  - id: IN-02
    severity: info
    disposition: open
    title: "Unused `import os` in test_species.py"
  - id: IN-03
    severity: info
    disposition: open
    title: "Misleading fixture comment — \"JPEG header bytes (>=200 bytes)\" but data is 104 bytes"
  - id: IN-04
    severity: info
    disposition: open
    title: "Three tests create temp dirs inline and clean up only after assertions — leak on failure; fixture pattern duplicated"
  - id: IN-05
    severity: info
    disposition: open
    title: "Missing trailing newline at end of three new files"
  - id: IN-06
    severity: info
    disposition: open
    title: "Coverage gaps — empty-species fallback edge and arm-entry handling untested"
  - id: IN-07
    severity: info
    disposition: open
    title: "Redundant walrus recomputation shadows module constant in `opossum_photo()` (pre-existing)"
  - id: IN-08
    severity: info
    disposition: open
    title: "MonitorAppweb test suite is red — 5 pre-existing stale failures erode regression signal (out-of-phase-scope files)"
open: 12
total: 12
recorded: 2026-12-18T04:59:44Z
---

# Phase 03: Code Review Disposition

| Finding | Severity | Disposition | Source |
|---------|----------|-------------|--------|
| WR-01 | warning | open | - |
| WR-02 | warning | open | - |
| WR-03 | warning | open | - |
| WR-04 | warning | open | - |
| IN-01 | info | open | - |
| IN-02 | info | open | - |
| IN-03 | info | open | - |
| IN-04 | info | open | - |
| IN-05 | info | open | - |
| IN-06 | info | open | - |
| IN-07 | info | open | - |
| IN-08 | info | open | - |

Dispositions: `open` (recorded, not yet triaged), `fixed`, `skipped`, `deferred`.
Set `deferred` by hand and put the reason in the Source cell; both are preserved. A `|` in the reason is kept as prose and escaped on the next run.
Re-running the gate keeps every row it can. A row the current review no longer reports is kept and its Source cell flagged, so a finding does not leave this record silently. ONE exception: when a finding id is REUSED by a different finding, the earlier decision cannot keep a row — the id is taken — and it is dropped. A RECORDED decision (anything but `open`) is named on the console when that happens; a row still at `open` is replaced silently, because `open` records no decision to lose.