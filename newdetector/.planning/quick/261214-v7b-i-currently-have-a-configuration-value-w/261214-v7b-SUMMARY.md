---
phase: quick
plan: 261214-v7b
subsystem: detection config
tags: [config, detection, threshold, time-of-day, CFG-01]
dependency_graph:
  requires: []
  provides: [time-of-day diff threshold selection]
  affects: [detection, config, system.json-template]
tech_stack:
  added: []
  patterns: [time-of-day-threshold-selection]
key_files:
  created: []
  modified:
    - newdetector/Modules/Config/ConfigLoader.cs
    - newdetector/Modules/Detection/DetectionEngine.cs
    - newdetector/tests/NewDetector.Detection.Tests/DetectionEngineTests.cs
decisions:
  - "Split DiffThresholdPercent into DiffThresholdPercentDay (default 3.0) and DiffThresholdPercentNight (default 0.5); daytime window is 7am-6pm local (hour >= 7 && hour < 18), deliberately distinct from ApplyDaytimeRule's 7am-5pm opossum window."
  - "DetectionEngine.Analyze selects the threshold via ResolveDiffThreshold(config, DateTime.Now) at the single consumption site; ApplyDaytimeRule left unmodified."
  - "Diff-gate tests set BOTH Day and Night to the same value so they remain time-of-day independent (Analyze picks day/night from DateTime.Now)."
  - "Repaired 3 pre-existing stale test failures by writing a recent last_ollama_call.txt timestamp (suppresses the ForceFreshIntervalSeconds time gate) and writing temp.jpg (the diff gate reads it from disk)."
metrics:
  completed: 2026-12-15
  tasks: 2
  commits: 2
  duration: ~30min
status: complete
actuals:
  tokens: 2796
  tasks: 2
  commits: 2
  plan_head_before: 2c2c51a5c1ef00ad4a8152d6fed02113b9cef3c4
  plan_head_after: bc2ce28ad6cfbbfe30cf379dcfd81bb413391dab
requirements-completed: [CFG-01]
---

# Quick Task 261214-v7b: Split the single diff threshold into time-of-day day/night values

Replaced the single `diff_threshold_percent` config value with two time-of-day values — `diff_threshold_percent_day` (7am–6pm, default 3.0) and `diff_threshold_percent_night` (6pm–7am, default 0.5) — and wired `DetectionEngine.Analyze` to select between them by local wall-clock hour. The detection test suite is now fully green (10 passed / 0 failed), including 3 repaired pre-existing stale failures and 2 new boundary tests.

## What was done

### Task 1 — Split the config key and wire time-of-day threshold selection (commit d0c0d03)
- `newdetector/Modules/Config/ConfigLoader.cs`: replaced `[JsonPropertyName("diff_threshold_percent")] DiffThresholdPercent = 0.2` with `DiffThresholdPercentDay = 3.0` (`diff_threshold_percent_day`) and `DiffThresholdPercentNight = 0.5` (`diff_threshold_percent_night`). Other DetectionConfig properties untouched.
- `newdetector/Modules/Detection/DetectionEngine.cs`: added `DayThresholdStartHour = 7` / `DayThresholdEndHour = 18` consts, `IsDaytimeThresholdWindow(DateTime)`, and `ResolveDiffThreshold(DetectionConfig, DateTime)`. Changed the single consumption site (`Analyze`, the diff gate) from `detectionConfig.DiffThresholdPercent` to `ResolveDiffThreshold(detectionConfig, DateTime.Now)`.
- `ApplyDaytimeRule` (7am–5pm opossum→cat) left exactly as-is — different boundaries, different purpose, explicitly out of scope.
- Verified: `dotnet build newdetector/newdetector.csproj` → 0 errors (1 pre-existing OllamaLogger.cs warning, unrelated). Old `DiffThresholdPercent` property → 0 references in Modules.

### Task 2 — Update and repair the test suite (commit bc2ce28)
- Updated all 5 `new DetectionConfig { DiffThresholdPercent = X }` usages to `{ DiffThresholdPercentDay = X, DiffThresholdPercentNight = X }` (both set to the same value → time-of-day independent).
- Repaired the 3 pre-existing stale failures (ImageDiff_EmptyBaseline_DiffReturnsZero, ImageDiff_IdenticalImages_DiffBelowThreshold, ImageDiff_ConfigurableThreshold_RespectsSetting): the test constructor now writes a recent `DateTime.UtcNow` timestamp to `last_ollama_call.txt` (so the ForceFreshIntervalSeconds time gate does not fire and the diff gate is evaluated), and each ImageDiff test writes `temp.jpg` with the intended current-frame content (the diff gate reads temp.jpg from disk; a missing file yields diff=100).
- Added `temp.jpg` to `CleanupStateFiles` so tests do not leak it between runs.
- Added 2 new deterministic boundary tests: `ResolveDiffThreshold_DayHours_ReturnsDayValue` (07:00, 12:00, 17:59 → 3.0) and `ResolveDiffThreshold_NightHours_ReturnsNightValue` (18:00, 23:00, 00:00, 06:59 → 0.5).
- Verified: `dotnet test` → **10 passed / 0 failed** (baseline was 3 failed / 5 passed / 8 total). Old `DiffThresholdPercent` property → 0 references in Modules+tests.

## Deviations from Plan

### 1. [Rule 3 - Blocking] system.json template could not be updated from the worktree-isolated run
- **Found during:** Task 1
- **Issue:** `newdetector/system.json` is gitignored (`.gitignore:33`), so it exists only in the main checkout's working tree and was never checked out into the executor worktree. The worktree path guard denied editing the shared-checkout path (`C:/AnimalDetectorRoot/newdetector/system.json`). Per task constraints, the denial was reported rather than worked around via Bash.
- **Impact:** The repo template `newdetector/system.json` still carries the old `"diff_threshold_percent": 0.1` key. **The application still behaves correctly**: System.Text.Json ignores the unknown old key, and the new `diff_threshold_percent_day`/`_night` keys fall back to the compiled-in defaults (3.0 day / 0.5 night) — the user's desired initial values.
- **Required manual step:** Replace the line `"diff_threshold_percent": 0.1,` in `C:/AnimalDetectorRoot/newdetector/system.json` with:
  ```json
      "diff_threshold_percent_day": 3.0,
      "diff_threshold_percent_night": 0.5,
  ```
  (The production config at `C:\altcode\AnimalDetector\system.json` receives this via `deploy.ps1`, a user action.)

### 2. [Execution-environment note] Worktree isolation vs. sequential-on-main-checkout intent
- The orchestrator dispatched this as a SEQUENTIAL run on the main working tree, but the harness isolated the agent in worktree `C:\AnimalDetectorRoot\.claude\worktrees\agent-a8ef9e815797bf599` (branch `worktree-agent-a8ef9e815797bf599`) and blocked git/write operations against the shared checkout. The worktree branch was fast-forwarded to master (2c2c51a) before editing, so the code changes are based on the current committed state.
- **The orchestrator must merge branch `worktree-agent-a8ef9e815797bf599` back into master** (commits d0c0d03, bc2ce28).
- **Pre-existing uncommitted changes preserved:** the main checkout's working tree still holds the user's uncommitted `ConfigLoader.cs` edits (RgbDeltaThreshold default 15, OllamaConfig.Model default qwencritter25). These were NOT reverted — they live in the main checkout's working tree, untouched by the worktree commits. The user must commit or stash them before the merge (git will refuse a merge that overwrites uncommitted local changes to ConfigLoader.cs).

**Total deviations:** 1 auto-fixed/blocking (system.json template, reported not worked around) + 1 execution-environment note.
**Impact on plan:** All code-level must-haves achieved (time-of-day threshold selection, green test suite, 0-error build). The only outstanding item is the gitignored system.json template edit, which requires a manual step on the main checkout.

## Issues Encountered
- Worktree path guard denied editing the shared-checkout `system.json` (gitignored file). Reported per constraints; manual step documented above.
- The worktree was initially at a stale base (15397a5); fast-forwarded to master (2c2c51a) before editing so the changes apply to the current committed state.

## Self-Check: PASSED
- `dotnet build newdetector/newdetector.csproj` → 0 errors.
- `dotnet test newdetector/tests/NewDetector.Detection.Tests` → 10 passed / 0 failed (3 pre-existing failures repaired, 2 new boundary tests added).
- Old `DiffThresholdPercent` property → 0 references in newdetector/Modules and newdetector/tests.
- `ApplyDaytimeRule` (7am–5pm opossum→cat) unmodified.
- Commits d0c0d03 (Task 1) and bc2ce28 (Task 2) exist on branch `worktree-agent-a8ef9e815797bf599`.
- Pre-existing uncommitted ConfigLoader.cs changes (RgbDeltaThreshold=15, Model=qwencritter25) preserved in the main checkout's working tree (not reverted).
