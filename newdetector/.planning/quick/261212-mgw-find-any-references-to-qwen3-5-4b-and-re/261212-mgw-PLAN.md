---
phase: quick
plan: 261212-mgw
type: execute
wave: 1
depends_on: []
files_modified:
  - quickvalidator/ollama-batcher/Program.cs
  - quickvalidator/ollama-batcher/Properties/launchSettings.json
  - quickvalidator/quickvalidator.bat
  - quickvalidator/quickvalidator2.bat
  - quickvalidator/quickvalidator3.bat
  - quickvalidator/quickvalidator4.bat
  - quickvalidator/quickvalidator5.bat
  - quickvalidator/quickvalidator6.bat
  - quickvalidator/results/README.md
  - README.md
  - app-dependencies.md
  - how-it-works.svg
autonomous: true
requirements:
  - MAINT-01
estimate:
  tokens: 35000
  raw_tokens: 35000
  tasks: 3
  confidence: low
must_haves:
  truths:
    - "No file in the LIVE tree (excluding the do-not-touch historical/backup dirs listed in the constraints) contains the string qwen3.5:4b, except the one intentional historical note in app-dependencies.md."
    - "All quickvalidator API-call references (ollama-batcher --model default, launchSettings.json, quickvalidator1-6.bat) now pass qwencritter25 as the model name."
    - "The live newdetector model name is unchanged: newdetector/system.json and ConfigLoader.cs default remain qwencritter25."
    - "quickvalidator/results/README.md exists and explains that the historical results were produced with qwen3.5:4b, which is no longer used."
    - "Both quickvalidator/ollama-batcher and newdetector build with 0 errors after the changes."
  artifacts:
    - "quickvalidator/results/README.md"
    - "quickvalidator/ollama-batcher/Program.cs"
    - "quickvalidator/ollama-batcher/Properties/launchSettings.json"
    - "quickvalidator/quickvalidator.bat through quickvalidator6.bat"
    - "README.md"
    - "app-dependencies.md"
    - "how-it-works.svg"
  key_links:
    - "The --model argument passed by quickvalidator*.bat and the ollama-batcher default must be the Ollama API name qwencritter25 (NOT the GGUF file name qwen25vl_critter), matching newdetector/system.json and ConfigLoader.cs."
---

<objective>
Expunge every LIVE reference to the retired model name `qwen3.5:4b` from the quickvalidator source, the quickvalidator batch launchers, and the root documentation, replacing API-call references with the current Ollama API model name `qwencritter25`. Preserve the historical recorded results under quickvalidator/results/ untouched, and add a note (in quickvalidator/results/README.md and app-dependencies.md) making clear to future agents that qwen3.5:4b was the model used for those historical runs and is NO LONGER USED.

Purpose: The model was renamed/replaced. Stale qwen3.5:4b references in live source, launchers, and docs would mislead future agents and break the batch validators if run against a machine that no longer has that model.
Output: All live qwen3.5:4b references replaced or annotated; historical results preserved with an explanatory README; both .NET projects still build.
</objective>

<execution_context>
@~/.claude/gsd-core/workflows/execute-plan.md
@~/.claude/gsd-core/templates/summary.md
</execution_context>

<context>
@.planning/STATE.md

# PATH CONVENTION (read first):
# The git root is C:\AnimalDetectorRoot. The session/executor cwd is C:\AnimalDetectorRoot\newdetector
# (a SUBDIRECTORY of the git root). ALL paths in this plan body are relative to the git root
# C:\AnimalDetectorRoot. Before running any command, cd to the git root:
#   cd /c/AnimalDetectorRoot
# Git commands (add/commit) run from the repo root C:\AnimalDetectorRoot.

# VERIFIED AT PLANNING TIME (2026-12-12) against the live working tree:

# --- LIVE newdetector config: ALREADY CORRECT — DO NOT CHANGE ---
# newdetector/system.json line 17: "model": "qwencritter25"  (correct per user decision 3)
# newdetector/Modules/Config/ConfigLoader.cs line 192: default "qwencritter25"  (correct)
# ConfigLoader.cs lines 65-105 implement safe fallbacks: if system.json is missing, null, or
# unparseable, it logs and uses the compiled-in defaults (which include qwencritter25). No change needed.

# --- LIVE quickvalidator source WITH qwen3.5:4b (API-call refs -> become qwencritter25) ---
# quickvalidator/ollama-batcher/Program.cs line 142: help text "  --model    Ollama model name (default: qwen3.5:4b)"
# quickvalidator/ollama-batcher/Program.cs line 194: `model = "qwen3.5:4b";` (the no-arg default)
# quickvalidator/ollama-batcher/Properties/launchSettings.json line 5: commandLineArgs contains "--model qwen3.5:4b"
# quickvalidator/quickvalidator.bat line 1: --model qwen3.5:4b
# quickvalidator/quickvalidator2.bat line 1: --model qwen3.5:4b
# quickvalidator/quickvalidator3.bat lines 1,3: --model qwen3.5:4b
# quickvalidator/quickvalidator4.bat lines 1,3: --model qwen3.5:4b
# quickvalidator/quickvalidator5.bat line 2 (REM comment), lines 6,9: qwen3.5:4b
# quickvalidator/quickvalidator6.bat lines 4,7: --model qwen3.5:4b

# --- ROOT DOCUMENTATION with qwen3.5:4b ---
# README.md line 68: "3. **Ollama `qwen3.5:4b`** (local): vision model receives JPEG ..."
# app-dependencies.md line 83: model table row "| **qwen3.5:4b** | ~4B params | ..."
# app-dependencies.md line 84: qwen2.5vl row says "Interim upgrade from qwen3.5:4b ..."
# app-dependencies.md line 89: "ollama pull qwen3.5:4b"
# app-dependencies.md line 230: checklist "- [ ] **Ollama models**: `qwen3.5:4b` and/or `qwen3.6:35b` ..."
# how-it-works.svg line 335: <text ...>qwen3.5:4b</text> (Stage 1 INITIAL box, labeled "(current default)")

# --- HISTORICAL / DO-NOT-TOUCH (leave completely untouched) ---
# quickvalidator/results/** (3,935 files) — historical recorded runs; preserved per user decision 1.
# "newdetector - windows/**" — backup copy.
# newdetector/.claude/worktrees/** — historical worktrees.
# Any ".planning - Copy", .vs/**, newdetector/.publish/**, newdetector.zip.
# newdetector/.planning/** historical planning docs (PROJECT.md, ROADMAP.md, REQUIREMENTS.md,
#   PLAN.md, phases/01-.../01-PLAN.md contain qwen3.5:4b as historical records — LEAVE THEM).
# newdetector/planning/ — historical; leave.

# --- GIT STATE NOTE ---
# quickvalidator/quickvalidator2.bat .. quickvalidator10.bat and quickvalidator/results/ are
# UNTRACKED in git (they show as ?? in git status). quickvalidator/quickvalidator.bat (the original)
# IS tracked. This does not change the edit tasks — files are edited in place regardless of tracking.
# If the execution workflow commits, it may need to `git add` the untracked bat files; that is the
# workflow's call, not a plan change. newdetector/.planning/ is gitignored, so this PLAN.md is a local
# planning artifact.

# --- OUT-OF-SCOPE OBSERVATIONS (do NOT change) ---
# quickvalidator/quickvalidator7.bat and quickvalidator10.bat already use qwencritter25 (correct).
# quickvalidator/quickvalidator8.bat and quickvalidator9.bat use "qwencritter26" — a DIFFERENT model
#   name, not qwen3.5:4b; out of scope, leave untouched.
# Program.cs help example (~line 148) uses "--model qwen3.6:35b" — a DIFFERENT model (the user's
#   chat model); do NOT touch qwen3.6:35b references anywhere.
# MonitorAppweb: no qwen3.5:4b references found.
</context>

<tasks>

<task type="auto">
  <name>Task 1: Replace API-call references in quickvalidator source and batch launchers</name>
  <files>quickvalidator/ollama-batcher/Program.cs, quickvalidator/ollama-batcher/Properties/launchSettings.json, quickvalidator/quickvalidator.bat, quickvalidator/quickvalidator2.bat, quickvalidator/quickvalidator3.bat, quickvalidator/quickvalidator4.bat, quickvalidator/quickvalidator5.bat, quickvalidator/quickvalidator6.bat</files>
  <action>
Replace every occurrence of the retired model name `qwen3.5:4b` with the current Ollama API model name `qwencritter25` in the quickvalidator source and batch launchers. Per user decision 3, API-call references (the --model argument / model default) MUST become `qwencritter25` — NOT `Qwen25Vl_Critter` / `qwen25vl_critter` (that is the GGUF model-file name and must NOT be used in API calls).

Exact edits (all paths relative to git root C:\AnimalDetectorRoot; cd there first):
1. quickvalidator/ollama-batcher/Program.cs line 142: change the help text `--model    Ollama model name (default: qwen3.5:4b)` to `(default: qwencritter25)`.
2. quickvalidator/ollama-batcher/Program.cs line 194: change `model = "qwen3.5:4b";` to `model = "qwencritter25";`.
3. quickvalidator/ollama-batcher/Properties/launchSettings.json line 5: in commandLineArgs change `--model qwen3.5:4b` to `--model qwencritter25`. Leave the rest of the commandLineArgs string (folder path, prompt) unchanged.
4. quickvalidator/quickvalidator.bat, quickvalidator2.bat, quickvalidator3.bat, quickvalidator4.bat, quickvalidator5.bat, quickvalidator6.bat: replace every occurrence of `qwen3.5:4b` with `qwencritter25`. This includes the REM comment on quickvalidator5.bat line 2 ("Optimized for speed + accuracy on qwen3.5:4b" -> "...on qwencritter25"). Only the model-name token changes; do not alter prompts, folder paths, or exe paths.

DO NOT touch: quickvalidator7.bat, quickvalidator8.bat, quickvalidator9.bat, quickvalidator10.bat (7 and 10 already use qwencritter25; 8 and 9 use qwencritter26 — out of scope). DO NOT touch any qwen3.6:35b reference (e.g. the Program.cs help example). DO NOT touch quickvalidator/results/**.

After editing, verify with:
  cd /c/AnimalDetectorRoot && grep -rn "qwen3\.5:4b" quickvalidator --exclude-dir=results
This must return ZERO lines. Then build:
  cd /c/AnimalDetectorRoot && dotnet build quickvalidator/ollama-batcher/ollama-batcher.csproj --nologo -v q
This must succeed with 0 errors.
  </action>
  <verify>
    <automated>cd /c/AnimalDetectorRoot && grep -rn "qwen3\.5:4b" quickvalidator --exclude-dir=results | wc -l</automated>
    <automated>cd /c/AnimalDetectorRoot && dotnet build quickvalidator/ollama-batcher/ollama-batcher.csproj --nologo -v q</automated>
  </verify>
  <done>
The grep count is 0 (no qwen3.5:4b anywhere in quickvalidator source/launchers outside results/). ollama-batcher.csproj builds with 0 errors. All six quickvalidator1-6.bat files and the ollama-batcher default now reference qwencritter25.
  </done>
</task>

<task type="auto">
  <name>Task 2: Update root documentation and add the historical-results note</name>
  <files>README.md, app-dependencies.md, how-it-works.svg, quickvalidator/results/README.md</files>
  <action>
Update the root documentation to remove qwen3.5:4b references and make the API-name vs GGUF-file-name distinction clear (per user decision 3). Add the historical note required by user decision 1. All paths relative to git root C:\AnimalDetectorRoot.

1. README.md line 68: change `3. **Ollama \`qwen3.5:4b\`** (local): vision model receives JPEG ...` to reference the current model, e.g. `3. **Ollama \`qwencritter25\`** (local): vision model receives JPEG -> text prompt asking it to classify animals on the porch. (API name \`qwencritter25\`; the underlying GGUF model file is \`qwen25vl_critter\`, a.k.a. Qwen25Vl_Critter.)`. Keep the rest of the line/section intact.

2. app-dependencies.md — four edits plus one new note:
   a. Line 83 (model table row): replace the `**qwen3.5:4b**` row with a row for the current model, e.g. `| **qwencritter25** | custom (Qwen2.5-VL based) | Vision (custom) | Current default model for both \`newdetector\` and \`ollama-batcher\` (per \`system.json\` default + batch help text). Ollama API name is \`qwencritter25\`; the underlying GGUF model file is \`qwen25vl_critter\` (Qwen25Vl_Critter). | All detection |`.
   b. Line 84 (qwen2.5vl row): remove the `from qwen3.5:4b` phrase — change "Interim upgrade from qwen3.5:4b — better image understanding; ..." to "Interim upgrade path — better image understanding; ...". Keep the rest of the row.
   c. Line 89 (pull command block): remove the `ollama pull qwen3.5:4b` line. Keep `ollama pull qwen2.5vl`. Add a note under the block: `> Note: The current default model \`qwencritter25\` is a local custom model (underlying GGUF model file: \`qwen25vl_critter\`); it is installed locally, not pulled from the Ollama registry.`
   d. Line 230 (checklist): change `- [ ] **Ollama models**: \`qwen3.5:4b\` and/or \`qwen3.6:35b\` (pull via CLI)` to `- [ ] **Ollama models**: \`qwencritter25\` (local custom model — see section 5 note) and/or \`qwen3.6:35b\` (pull via CLI)`. KEEP the qwen3.6:35b reference (different model, do not touch).
   e. NEW historical note (user decision 1): add a blockquote near the model table in section 5: `> **Historical note:** Earlier recorded validation runs (see \`quickvalidator/results/\`) were produced with the model \`qwen3.5:4b\`, which is NO LONGER USED. Those result files are preserved unchanged as a historical record. The current default model is \`qwencritter25\` (Ollama API name; underlying GGUF model file: \`qwen25vl_critter\`).` This is the ONE intentional remaining qwen3.5:4b reference in live documentation.

3. how-it-works.svg line 335: change the text element content `qwen3.5:4b` to `qwencritter25`. Only the model-name text changes; do not restructure the SVG or alter other elements (the "(current default)" label below it stays and remains accurate).

4. CREATE quickvalidator/results/README.md (new file) with content that makes the historical status unambiguous to future agents:
   - State that the files in this directory are historical recorded validation runs.
   - State that those runs were produced with the Ollama model `qwen3.5:4b`, which is NO LONGER USED.
   - State the current model: Ollama API name `qwencritter25`; underlying GGUF model file `qwen25vl_critter` (a.k.a. Qwen25Vl_Critter).
   - State that these result files are intentionally preserved UNCHANGED as a historical record and must NOT be rewritten or regenerated.

DO NOT touch: any qwen3.6:35b reference, quickvalidator/results/** data files, newdetector/.planning/** or newdetector/planning/** historical planning docs, "newdetector - windows/**", .vs/**, .publish/**, worktrees.
  </action>
  <verify>
    <automated>cd /c/AnimalDetectorRoot && grep -c "qwen3\.5:4b" README.md how-it-works.svg</automated>
    <automated>cd /c/AnimalDetectorRoot && grep -n "qwen3\.5:4b" app-dependencies.md</automated>
    <automated>cd /c/AnimalDetectorRoot && test -f quickvalidator/results/README.md && echo README_EXISTS</automated>
  </verify>
  <done>
README.md and how-it-works.svg contain zero qwen3.5:4b references. app-dependencies.md contains qwen3.5:4b ONLY in the intentional historical note (exactly one occurrence). quickvalidator/results/README.md exists and explains the historical status. The API-name vs GGUF-file-name distinction is documented.
  </done>
</task>

<task type="auto">
  <name>Task 3: Full-tree verification — grep, builds, and config confirmation</name>
  <files>none (verification only)</files>
  <action>
Run the final verification sweep from the git root C:\AnimalDetectorRoot (cd /c/AnimalDetectorRoot first).

1. LIVE-TREE GREP: confirm zero remaining qwen3.5:4b references outside the historical/do-not-touch locations. Run:
   cd /c/AnimalDetectorRoot && grep -ril "qwen3\.5:4b" . --exclude-dir=results --exclude-dir=.vs --exclude-dir=bin --exclude-dir=obj --exclude-dir=.publish --exclude-dir="newdetector - windows" --exclude-dir=.claude --exclude-dir=node_modules 2>/dev/null | grep -v "quickvalidator/results" | grep -v "\.planning" | grep -v "/planning/" | sort
   EXPECTED RESULT: the ONLY file listed is ./app-dependencies.md (the intentional historical note added in Task 2). If any other file appears, it is an in-scope miss — fix it per Task 1/Task 2 rules and re-run. (Note: newdetector/.planning/** and quickvalidator/results/** are historical records and are intentionally excluded; "newdetector - windows/**", .vs, .publish, worktrees, and newdetector.zip are backups and intentionally excluded.)

2. BUILD quickvalidator: cd /c/AnimalDetectorRoot && dotnet build quickvalidator/ollama-batcher/ollama-batcher.csproj --nologo -v q — must succeed with 0 errors.

3. BUILD newdetector: cd /c/AnimalDetectorRoot && dotnet build newdetector/newdetector.csproj --nologo -v q — must succeed with 0 errors (confirms the live newdetector project is unaffected; its model name was intentionally NOT changed).

4. CONFIRM live newdetector config is unchanged and correct:
   cd /c/AnimalDetectorRoot && grep -n "qwencritter25" newdetector/system.json newdetector/Modules/Config/ConfigLoader.cs
   EXPECTED: system.json shows "model": "qwencritter25" and ConfigLoader.cs line ~192 default is "qwencritter25". These must NOT have been modified by this task set.

5. CONFIRM the historical results were not rewritten. NOTE: quickvalidator/results/ is UNTRACKED in git (the whole directory shows as ?? in git status), so git status cannot detect modifications there. Instead confirm the historical data files still contain the retired model name (i.e. they were NOT rewritten): cd /c/AnimalDetectorRoot && grep -rl "qwen3\.5:4b" quickvalidator/results | wc -l — this must still return a large count (thousands), proving the historical files are untouched. The only NEW file added under results/ is README.md.

6. Confirm no qwen3.6:35b reference was accidentally altered: cd /c/AnimalDetectorRoot && grep -rn "qwen3\.6:35b" quickvalidator/ollama-batcher/Program.cs app-dependencies.md | head — the pre-existing qwen3.6:35b references must still be present and unchanged.
  </action>
  <verify>
    <automated>cd /c/AnimalDetectorRoot && grep -ril "qwen3\.5:4b" . --exclude-dir=results --exclude-dir=.vs --exclude-dir=bin --exclude-dir=obj --exclude-dir=.publish --exclude-dir="newdetector - windows" --exclude-dir=.claude --exclude-dir=node_modules 2>/dev/null | grep -v "quickvalidator/results" | grep -v "\.planning" | grep -v "/planning/" | sort</automated>
    <automated>cd /c/AnimalDetectorRoot && dotnet build quickvalidator/ollama-batcher/ollama-batcher.csproj --nologo -v q && dotnet build newdetector/newdetector.csproj --nologo -v q</automated>
  </verify>
  <done>
The live-tree grep lists only ./app-dependencies.md (the intentional historical note). Both projects build with 0 errors. newdetector/system.json and ConfigLoader.cs still default to qwencritter25 (unchanged). No historical results files were modified. qwen3.6:35b references are intact.
  </done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

No new trust boundaries are introduced. This is a text/config rename across local source, batch launchers, and documentation. The model name passed to the local Ollama endpoint changes from a retired name to the current one; no new external surface, no auth/input-trust change.

## STRIDE Threat Register

| Threat ID | Category | Component | Severity | Disposition | Mitigation Plan |
|-----------|----------|-----------|----------|-------------|-----------------|
| T-QUICK-261212-mgw-01 | Denial of Service / D | quickvalidator batch launchers | low | mitigate | Batch launchers referencing a retired model name would fail at runtime if run on a host without that model; Task 1 replaces them with the current API name qwencritter25. |
| T-QUICK-261212-mgw-02 | Information Disclosure / I | quickvalidator/results/** historical data | low | accept | Historical results are preserved unchanged per user decision 1; a README documents their historical status. No sensitive data is exposed by this change. |
| T-QUICK-261212-mgw-SC | Tampering | package installs | n/a | accept | No package-manager installs in this plan. |
</threat_model>

<verification>
- Live-tree grep (Task 3 step 1) lists only ./app-dependencies.md (the intentional historical note) — zero other qwen3.5:4b references in the live tree.
- quickvalidator/ollama-batcher/ollama-batcher.csproj builds with 0 errors.
- newdetector/newdetector.csproj builds with 0 errors.
- newdetector/system.json and ConfigLoader.cs default remain qwencritter25 (unchanged).
- quickvalidator/results/** data files are unmodified (git status shows no modifications there); only the new README.md is added.
- qwen3.6:35b references are intact.
</verification>

<success_criteria>
- Every LIVE qwen3.5:4b reference is either replaced with qwencritter25 (API-call sites) or annotated as historical (app-dependencies.md note + quickvalidator/results/README.md).
- Historical recorded results under quickvalidator/results/ are preserved byte-for-byte.
- The live newdetector model name (qwencritter25) is unchanged.
- Both .NET projects build with 0 errors.
</success_criteria>

<output>
Create `.planning/quick/261212-mgw-find-any-references-to-qwen3-5-4b-and-re/261212-mgw-SUMMARY.md` when done
</output>
