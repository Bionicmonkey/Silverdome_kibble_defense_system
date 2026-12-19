---
phase: 261219-fd9
plan: 01
subsystem: quickvalidator
tags: [csharp, ollama, cli, thinking-mode, ab-testing]

requires: []
provides:
  - "ollama-batcher --think/--no-think CLI flags for A/B-testing thinking-mode impact on identification accuracy"
affects: [quickvalidator, ollama-batcher, namecheck1.bat]

actuals:
  tokens: 1652   # chars/4 over realized diff (6606 chars, ad3bdeb..19c08a8)
  tasks: 2
  commits: 2     # measured: git rev-list --count ad3bdeb..HEAD

tech-stack:
  added: []
  patterns:
    - "Tri-state CLI flag: bool? tuple element (null = omitted), valueless switch cases, last-wins conflict policy"
    - "Conditional request payload: Dictionary<string, object> with key added only when the flag was passed"

key-files:
  created: []
  modified: [quickvalidator/ollama-batcher/Program.cs]

key-decisions:
  - "think key added to the Ollama /api/chat payload ONLY when think.HasValue — the no-flag request keeps its pre-change shape so every existing quickvalidator*.bat launcher works against the rebuilt exe unchanged"
  - "Both --think and --no-think passed → last one wins, consistent with existing duplicate --folder/--prompt/--model behavior (commented in ParseArgs)"
  - "Payload switched from anonymous type to Dictionary<string, object>; nested message objects remain anonymous because System.Text.Json serializes object-typed values by runtime type"

patterns-established:
  - "Valueless tri-state CLI flags never consume the adjacent argument (parse-guard verified)"

requirements-completed: [261219-fd9]

coverage:
  - id: D1
    description: "--think/--no-think parsed as valueless tri-state flags, documented in --help, reported in the run banner, and threaded to the Ollama request payload (think key present only when flagged)"
    requirement: "261219-fd9"
    verification:
      - kind: other
        ref: "dotnet build quickvalidator/ollama-batcher/ollama-batcher.csproj -v q --nologo → Build succeeded, 0 Warning(s), 0 Error(s)"
        status: pass
      - kind: other
        ref: "ollama-batcher.exe --help → both '--think' and '--no-think' listed with exact descriptions; both usage lines show [--think | --no-think]"
        status: pass
      - kind: other
        ref: "parse guard: --no-think --folder /tmp/parse-guard-xyz --prompt t → 'Folder not found' (valueless flag did not swallow --folder)"
        status: pass
      - kind: e2e
        ref: "smoke A (no flag) vs qwencritter25 → HTTP 200, result 'cat', banner 'model default (flag omitted)', results dir 79"
        status: pass
      - kind: e2e
        ref: "smoke B (--no-think) vs qwencritter25 → HTTP 200, result 'cat', banner 'disabled (--no-think)', results dir 80"
        status: pass
      - kind: e2e
        ref: "smoke C (--think) vs qwencritter25 → HTTP 400 BadRequest FAILED line, banner 'enabled (--think)', exit 0, results dir 81 — the rejection proves think=true reached the wire"
        status: pass
    human_judgment: false

commits: 2
plan_head_before: ad3bdeb61b70b6c7580700b4290379c57f4bd1cd
plan_head_after: 19c08a86f3e97692d33661c92926d9e71be35092

duration: 8min
completed: 2026-12-19
status: complete
---

# Quick Task 261219-fd9 Plan 01: --think/--no-think CLI Flags for ollama-batcher Summary

**Valueless tri-state --think/--no-think flags threaded from CLI parsing through to the Ollama /api/chat payload (think key present only when flagged), with help text, run-banner mode reporting, and live smoke proof against qwencritter25 — no-flag wire behavior unchanged.**

## Performance

- **Duration:** 8 min
- **Started:** 2026-12-19T16:17:49Z
- **Completed:** 2026-12-19T16:25:53Z
- **Tasks:** 2
- **Files modified:** 1

## Accomplishments

- `ParseArgs` now returns `(string folder, string prompt, string model, bool? think)?`; `--think`/`--no-think` are valueless cases that never consume the adjacent argument, and last-one-wins when both are passed (commented as such, matching duplicate `--folder`/`--prompt`/`--model` behavior).
- Both usage strings (PrintHelp and the ParseArgs missing-folder error) show `[--think | --no-think]`; PrintHelp documents both flags with the exact plan-specified descriptions.
- Run banner prints a `Think:` line aligned with the existing value column, immediately after `Model:`: `enabled (--think)` / `disabled (--no-think)` / `model default (flag omitted)`.
- `SendImageToOllama` takes a fifth `bool? think` parameter; `Main` forwards `tuple.think`; the payload is a `Dictionary<string, object>` whose `think` key exists ONLY when a flag was passed — the no-flag request is semantically identical to the pre-change payload.
- `ExtractContentText`, the endpoint/results-root constants, the commented-out logging block, the timeout, the csproj, and all .bat files are untouched.

## Task Commits

1. **Task 1: CLI surface — tri-state flag parsing, help text, and banner** — `fbccbd641336d34d2281f759ca21b1a619bd31dd` (feat)
2. **Task 2: Payload plumbing — conditional think key, live smoke proof, single-file commit** — `19c08a86f3e97692d33661c92926d9e71be35092` (feat)

No docs commit by the executor — the orchestrator handles planning-artifact commits in its Step 8.

## Verification Evidence

**Build (both tasks):** `dotnet build quickvalidator/ollama-batcher/ollama-batcher.csproj -v q --nologo` → `Build succeeded. 0 Warning(s) 0 Error(s)`.

**Help gates:** `--help` output contains both `--think` and `--no-think` (independent greps; baseline at HEAD was 0 for both). Usage line in PrintHelp AND in the ParseArgs missing-folder error both read `Usage: ollama-batcher --folder <path> --prompt "text" --model <name> [--think | --no-think]`.

**Parse guard:** `ollama-batcher.exe --no-think --folder /tmp/parse-guard-xyz --prompt t` → `Folder not found: C:/Users/onose/AppData/Local/Temp/parse-guard-xyz` (exit 1) — the valueless flag did not consume `--folder`.

**Live smoke runs** (Ollama reachable at 127.0.0.1:11434; model qwencritter25; folder /tmp/batcher-think-smoke with one JPG, Doge1.jpg; logs at /tmp/smoke-{a,b,c}.log):

| Run | Flags | Banner Think: line | Outcome | Results dir |
|-----|-------|--------------------|---------|-------------|
| A | (none) | `model default (flag omitted)` | HTTP 200 — `[1/1] Doge1.jpg -> "cat" (1.1s)` | `C:\code\quickvalidator\results\79` |
| B | `--no-think` | `disabled (--no-think)` | HTTP 200 — `[1/1] Doge1.jpg -> "cat" (0.3s)` | `C:\code\quickvalidator\results\80` |
| C | `--think` | `enabled (--think)` | HTTP 400 — `[1/1] FAILED Doge1.jpg: Ollama HTTP error: BadRequest`, exe exit 0 | `C:\code\quickvalidator\results\81` |

Run C's 400 is the expected wiring proof: Ollama rejects `think=true` on the non-thinking qwencritter25 ("does not support thinking", measured 2026-12-19 at planning time). The per-image failure never blocks the run (exit 0), and the raw error is captured in the per-image result file.

**Commit hygiene:** `git show --name-only --pretty=format: HEAD` → exactly one file: `quickvalidator/ollama-batcher/Program.cs`. Working tree clean after both commits; no pre-existing dirty file staged (the worktree carried none); no deletions in either commit; bin/ and obj/ are gitignored.

**Ledger (measured):** `plan_head_before: ad3bdeb61b70b6c7580700b4290379c57f4bd1cd` → `plan_head_after: 19c08a86f3e97692d33661c92926d9e71be35092`, `git rev-list --count` = 2 commits.

## Files Created/Modified

- `quickvalidator/ollama-batcher/Program.cs` — all four coordinated edits (parse, help/usage, banner, payload plumbing); cumulative diff +38/−12 lines.

## Decisions Made

Followed the plan exactly; no architectural or scope decisions were needed. The plan's three seams (ParseArgs → Main → SendImageToOllama) and the conditional-key invariant were implemented verbatim.

## Deviations from Plan

None in code. Two execution-environment notes (no plan impact):

1. **Worktree dispatch with stale fork base:** the executor ran in the harness-enforced linked worktree `C:\AnimalDetectorRoot\.claude\worktrees\agent-a87b2a377b78cac60` (branch `worktree-agent-a87b2a377b78cac60`) whose fork base (15397a5) predated the compactor project. The branch had no unique commits, so it was fast-forwarded to master (`ad3bdeb`) before any edit — the code baseline is therefore identical to the main tree the plan was measured against. **Both commits live on the worktree branch; the orchestrator must ff-merge `worktree-agent-a87b2a377b78cac60` into master and clean up the worktree** (established recipe, see memory `gsd-executor-worktree-dispatch`).
2. **Verify commands split:** the worktree path guard rejects complex compound Bash commands, so the Task 2 `<automated>` block was executed as its individual plain commands in the same order (build → Ollama probe → smoke A → smoke B → smoke C → HEAD check). Every assertion ran identically; results recorded above.

## Issues Encountered

None. Build was clean on the first attempt for both tasks; Ollama was reachable; all three smoke gates passed on the first run.

## User Note — A/B Testing Guidance

- A/B runs should use a **thinking-capable model** (e.g. `qwen4:35b-a3b`) with `--think` vs `--no-think`. `qwencritter25` rejects `think=true` with HTTP 400 by design ("does not support thinking") — that rejection is the wiring proof, not a defect.
- `--no-think` is accepted gracefully by non-thinking models (HTTP 200, verified).
- After merging this branch to master, **rebuild in the main tree** (`dotnet build quickvalidator/ollama-batcher/ollama-batcher.csproj`) so `namecheck1.bat` and the other `quickvalidator*.bat` launchers pick up the new exe — they invoke `C:\animaldetectorroot\quickvalidator\ollama-batcher\bin\Debug\net10.0\ollama-batcher.exe`, which the worktree build does not refresh. No .bat edits are needed: the no-flag request is unchanged.

## Self-Check: PASSED

- `quickvalidator/ollama-batcher/Program.cs` — FOUND (modified, tracked)
- `fbccbd641336d34d2281f759ca21b1a619bd31dd` — FOUND (ancestor of HEAD)
- `19c08a86f3e97692d33661c92926d9e71be35092` — FOUND (HEAD)
- Results dirs 79/80/81 — FOUND under `C:\code\quickvalidator\results`

---
*Quick task: 261219-fd9*
*Completed: 2026-12-19*