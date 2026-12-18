---
status: testing
phase: 03-web-compatibility-prompt-testing
source: [03-VERIFICATION.md]
started: 2026-12-18T05:10:40Z
updated: 2026-12-18T05:10:40Z
---

## Current Test

number: 1
name: Browser visual check of the timeline + dashboard
expected: |
  A renamed row (e.g. CAT (PUMPKIN)) shows the FULL label with a cat icon; a cat named e.g. Raccoon shows the cat icon (no opossum/raccoon mis-highlight); legacy rows (opossum) are unchanged with the opossum image; dashboard last-event icon is species-driven and the full label renders
awaiting: user response

## Tests

### 1. Browser visual check of the timeline + dashboard
expected: A renamed row (e.g. CAT (PUMPKIN)) shows the FULL label with a cat icon; a cat named e.g. Raccoon shows the cat icon (no opossum/raccoon mis-highlight); legacy rows (opossum) are unchanged with the opossum image; dashboard last-event icon is species-driven and the full label renders
result: [pending]

### 2. User prompt-iteration run (documented batcher invocation + identify_prompt.txt iteration)
expected: Batcher exits 0 with per-image answers in C:\code\quickvalidator\results\<runNumber>\results.txt; the user can iterate the prompt and see answers change; source events folder is never mutated
result: [pending]

## Summary

total: 2
passed: 0
issues: 0
pending: 2
skipped: 0
blocked: 0

## Gaps