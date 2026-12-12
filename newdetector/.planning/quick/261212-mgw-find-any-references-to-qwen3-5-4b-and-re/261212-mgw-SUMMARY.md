---
phase: quick
plan: 261212-mgw
subsystem: quickvalidator + root docs
tags: [maintenance, model-rename, docs, MAINT-01]
dependency_graph:
  requires: []
  provides: []
  affects: [quickvalidator, ollama-batcher, root-docs]
tech_stack:
  added: []
  patterns: [model-name-rename]
key_files:
  created:
    - quickvalidator/results/README.md
  modified:
    - quickvalidator/ollama-batcher/Program.cs
    - quickvalidator/ollama-batcher/Properties/launchSettings.json
    - quickvalidator/quickvalidator.bat
    - quickvalidator/quickvalidator2.bat
    - quickvalidator/quickvalidator3.bat
    - quickvalidator/quickvalidator4.bat
    - quickvalidator/quickvalidator5.bat
    - quickvalidator/quickvalidator6.bat
    - README.md
    - app-dependencies.md
    - how-it-works.svg
decisions:
  - "API-call references (ollama-batcher --model default, launchSettings.json, quickvalidator1-6.bat) use the Ollama API name qwencritter25, NOT the GGUF file name qwen25vl_critter (user decision 3)."
  - "Historical recorded results under quickvalidator/results/ preserved byte-for-byte; a new README.md documents their historical qwen3.5:4b status (user decision 1)."
  - "ConfigLoader.cs left untouched — it is a pre-existing uncommitted change in the LIVE tree, explicitly out of scope per the task constraints."
metrics:
  completed: 2026-12-12
  tasks: 3
  commits: 2
status: complete
actuals:
  tokens: 9000
  tasks: 3
  commits: 2
---

# Quick Task 261212-mgw: Expunge retired `qwen3.5:4b` from live quickvalidator source, launchers, and root docs

Replaced every LIVE reference to the retired model name `qwen3.5:4b` with the current Ollama API model name `qwencritter25` across the quickvalidator source, the six batch launchers, and the root documentation; preserved the historical recorded results untouched and added explanatory notes making the historical status unambiguous.

## What was done

### Task 1 — quickvalidator source + batch launchers (commit 24ff77f)
- `quickvalidator/ollama-batcher/Program.cs`: `--model` help-text default and the no-arg default (`model = "..."`) changed `qwen3.5:4b` → `qwencritter25`.
- `quickvalidator/ollama-batcher/Properties/launchSettings.json`: `commandLineArgs` `--model` changed to `qwencritter25`.
- `quickvalidator/quickvalidator.bat` … `quickvalidator6.bat`: every `qwen3.5:4b` occurrence (including the v5 REM comment) changed to `qwencritter25`. quickvalidator2-6.bat were untracked in git; they are now added to version control.
- Verified: `grep -rn "qwen3\.5:4b" quickvalidator --exclude-dir=results` → **0**. `dotnet build ollama-batcher.csproj` → **0 errors**.
- Untouched as required: quickvalidator7/10.bat (already `qwencritter25`), quickvalidator8/9.bat (`qwencritter26`, out of scope), the `qwen3.6:35b` help example in Program.cs.

### Task 2 — root documentation + historical note (commit b4e4cd1)
- `README.md`: AI-pipeline step 3 now references `qwencritter25` with the API-name vs GGUF-file-name distinction.
- `app-dependencies.md`: model-table row replaced with `qwencritter25`; `qwen2.5vl` row reworded ("Interim upgrade path"); `ollama pull qwen3.5:4b` removed from the pull block; checklist line updated; **one intentional historical note** added (the only remaining `qwen3.5:4b` reference in live docs).
- `how-it-works.svg`: Stage 1 model label changed to `qwencritter25`.
- `quickvalidator/results/README.md`: **new file** documenting that the historical runs used `qwen3.5:4b` (NO LONGER USED), the current model is `qwencritter25` (GGUF file `qwen25vl_critter`), and the result files must NOT be rewritten.
- Verified: README.md and how-it-works.svg → 0 `qwen3.5:4b`; app-dependencies.md → exactly 1 (the intentional historical note); results/README.md exists.

### Task 3 — full-tree verification (no commit; verification only)
- Live-tree grep: only `app-dependencies.md` carries `qwen3.5:4b` (the intentional historical note). See "Out-of-scope observation" below re: ConfigLoader.cs.
- `dotnet build ollama-batcher.csproj` → 0 errors. `dotnet build newdetector.csproj` → 0 errors (20 pre-existing CA1416 warnings, unrelated).
- LIVE `newdetector/system.json` line 17 = `"model": "qwencritter25"`; LIVE `ConfigLoader.cs` line 192 = `qwencritter25` — both unchanged by this task.
- Historical results intact: 1,458 files under `quickvalidator/results/` still contain `qwen3.5:4b` (not rewritten). Only the new README.md was added there.
- `qwen3.6:35b` references intact (Program.cs:147 help example, app-dependencies.md checklist).

## Out-of-scope observation (NOT a deviation — explicitly excluded by the task constraints)

`newdetector/Modules/Config/ConfigLoader.cs` is a **pre-existing uncommitted change** in the LIVE working tree (the constraints list it as unrelated to this task and instruct "never stage ConfigLoader.cs"). The LIVE file already defaults to `qwencritter25` (line 192), so the live-tree must-have truth holds. The committed/worktree copy of ConfigLoader.cs still contains `qwen3.5:4b` at line 183 — this is the pre-existing committed-state difference the user is addressing via their own uncommitted edit, and it was deliberately left untouched.

## Deviations from Plan

None. The plan was executed exactly as written. (The ConfigLoader.cs note above is an out-of-scope observation mandated by the task constraints, not a plan deviation.)

## Self-Check: PASSED

- quickvalidator source/launchers: 0 `qwen3.5:4b` (grep verified).
- Both .NET projects build with 0 errors.
- Historical results preserved (1,458 files still reference the retired model; only README.md added).
- Live newdetector model name (`qwencritter25`) unchanged.
- Commits 24ff77f (Task 1) and b4e4cd1 (Task 2) exist on branch `worktree-agent-a2fb6ee5cd2e10e5c`.
