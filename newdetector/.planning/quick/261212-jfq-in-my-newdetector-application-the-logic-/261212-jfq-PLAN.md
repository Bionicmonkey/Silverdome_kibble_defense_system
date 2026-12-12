---
phase: quick
plan: 261212-jfq
type: execute
wave: 1
depends_on: []
files_modified:
  - Modules/Detection/DetectionEngine.cs
  - Program.cs
autonomous: true
requirements:
  - IMPR-01
estimate:
  tokens: 40000
  raw_tokens: 40000
  tasks: 2
  confidence: low
must_haves:
  truths:
    - "Consensus-labeled event frames (opossum_consensus) are written ONLY at the moment the resolved consensus transitions from none to a bad animal."
    - "While the resolved consensus continues on the same bad animal, no consensus-labeled frames are written — only the ongoing per-frame event photo."
    - "dotnet build succeeds and the existing test suite shows no NEW failures beyond the 3 pre-existing ImageDiff baseline failures."
  artifacts:
    - "Modules/Detection/DetectionEngine.cs"
    - "Program.cs"
  key_links:
    - "The consensus-transition detection gates the DrainConsensusFrames call so consensus frames are emitted once per none->bad transition, not on every bad-animal frame."
---

<objective>
Eliminate redundant consensus image output for bad-animal detections. Currently every frame identified as a bad animal writes consensus-labeled event photos; the desired behavior is that consensus evidence frames are written ONLY at the moment the resolved consensus transitions from none -> bad animal (the prior frames that formed the consensus), and NOT on subsequent frames while the consensus continues on that same bad animal.

Purpose: The events folder is being flooded with duplicate/redundant consensus frames on every bad-animal frame. The user wants consensus evidence captured once, at the transition, and only ongoing capture frames thereafter.
Output: Corrected consensus-frame gating in DetectionEngine.cs and/or Program.cs; solution builds; no new test regressions.
</objective>

<execution_context>
@~/.claude/gsd-core/workflows/execute-plan.md
@~/.claude/gsd-core/templates/summary.md
</execution_context>

<context>
@.planning/STATE.md
@.planning/ROADMAP.md

# Root-cause investigation findings (verified at planning time against the live working tree):
# - Modules/Detection/DetectionEngine.cs: Analyze() resolves the consensus (majority vote over the
#   last 5 labels) and then stores the CURRENT frame into the rolling _imageBuffer whenever
#   `consensus != "none"` (the `if (consensus != "none") StoreConsensusImage(...)` block near the end
#   of Analyze). _imageBuffer capacity is 2 (ImageBufferSize).
# - Program.cs: the bad-animal branch calls DetectionEngine.DrainConsensusFrames() on EVERY frame where
#   badMatches contains opossum, and saves each drained frame as "opossum_consensus" via
#   EventManager.SaveEventJpg. There is NO tracking of the previous consensus label anywhere, so nothing
#   distinguishes the none->bad transition frame from subsequent continuing frames.
# - Result: consensus frames are emitted on every bad-animal frame (redundant), instead of only at the
#   none->bad transition.
# - tests/ contains NO consensus-related tests (grep for consensus/opossum/DrainConsensus returns nothing).
# - PRE-EXISTING TEST BASELINE (observed at HEAD before any change): 3 ImageDiff tests already FAIL —
#   ImageDiff_EmptyBaseline_DiffReturnsZero, ImageDiff_IdenticalImages_DiffBelowThreshold,
#   ImageDiff_ConfigurableThreshold_RespectsSetting. These are diff-gate tests (they read temp.jpg from
#   disk) and are UNRELATED to the consensus-frame bug. Do NOT treat them as regressions caused by this
#   change; the goal is to introduce no NEW failures beyond these 3.
</context>

<tasks>

<task type="auto">
  <name>Task 1: Gate consensus-frame output on the none->bad transition</name>
  <files>Modules/Detection/DetectionEngine.cs, Program.cs</files>
  <action>
Fix the root cause of redundant consensus-frame output so consensus-labeled frames are written ONLY at the moment the resolved consensus transitions from none -> a bad animal, and NOT on subsequent frames while the consensus continues on that same bad animal.

Root cause (verified): DetectionEngine.Analyze stores the current frame into _imageBuffer whenever the resolved consensus != "none", and Program.cs drains/saves those frames on EVERY bad-animal frame. Nothing tracks the previous consensus label, so the none->bad transition is indistinguishable from continuing frames.

Required behavior (from the user, must be implemented exactly):
  (1) At the moment consensus transitions none -> bad animal, output the prior frames that formed the consensus (the consensus evidence).
  (2) While consensus continues on the same bad animal, do NOT output consensus frames — only the ongoing per-frame event photo (the existing EventManager.SaveEventJpg(frameBytes, animal) call in the bad-animal branch stays as-is).

Implementation guidance (choose the cleanest seam; do not change the consensus majority-vote algorithm itself):
  - Track the previous resolved consensus label so the transition (none -> bad) can be detected. The consensus label is resolved inside DetectionEngine.Analyze; the good/bad classification lives in Program.cs (animalsConfig.Good / animalsConfig.Bad). Decide where the transition flag belongs: either DetectionEngine exposes whether the current frame is a consensus transition (e.g. a new field on DetectResult or a static accessor), or Program.cs tracks the previous bad-animal state across loop iterations. Keep the change minimal and coherent.
  - Gate the consensus-frame emission (the DrainConsensusFrames + SaveEventJpg("opossum_consensus") block in Program.cs) so it fires only on the transition frame, not on every bad-animal frame.
  - Preserve the ImageBufferSize=2 "prior 2 consensus frames" intent: ensure the frames written at the transition are the consensus evidence the user expects. If the current _imageBuffer fill condition (consensus != "none") cannot supply the intended evidence frames at the transition moment, adjust the fill condition so the transition emits the correct frames — but do NOT alter the consensus voting window/threshold.
  - Do not modify EventManager.cs or StateManager.cs unless investigation proves they are the actual redundancy source (planning-time grep showed consensus handling lives only in DetectionEngine.cs and Program.cs).
  - Avoid scope creep: this task fixes the consensus-frame redundancy only. Do not refactor unrelated detection logic.
  </action>
  <verify>
    <automated>dotnet build newdetector.csproj --nologo -v q</automated>
  </verify>
  <done>
Consensus-labeled frames are written only at the none->bad transition; while consensus continues on the same bad animal, no consensus frames are written. The solution builds with 0 errors.
  </done>
</task>

<task type="auto">
  <name>Task 2: Build and run the existing test suite (regression baseline)</name>
  <files>tests/NewDetector.Detection.Tests/NewDetector.Detection.Tests.csproj</files>
  <action>
Run the full build and the existing detection test suite from the project directory to confirm the Task 1 change introduces no new regressions.

Known baseline (observed at HEAD before this change): the detection test suite reports 3 pre-existing failures — ImageDiff_EmptyBaseline_DiffReturnsZero, ImageDiff_IdenticalImages_DiffBelowThreshold, ImageDiff_ConfigurableThreshold_RespectsSetting. These are diff-gate tests unrelated to the consensus-frame fix. The acceptance criterion is: no NEW failures beyond these 3, and the previously-passing tests still pass.

Note: the solution file (newdetector.slnx) references only the main project, so invoke the test project directly by path. If the 3 baseline failures change count or identity, investigate whether the Task 1 change caused it before proceeding.
  </action>
  <verify>
    <automated>dotnet test tests/NewDetector.Detection.Tests/NewDetector.Detection.Tests.csproj --nologo -v q</automated>
  </verify>
  <done>
dotnet build succeeds; dotnet test shows no failures beyond the 3 pre-existing ImageDiff baseline failures; no new test regressions introduced.
  </done>
</task>

</tasks>

<threat_model>
## Trust Boundaries

No new trust boundaries are introduced. This is an internal logic fix to when already-trusted detection frames are written to the local events folder.

## STRIDE Threat Register

| Threat ID | Category | Component | Severity | Disposition | Mitigation Plan |
|-----------|----------|-----------|----------|-------------|-----------------|
| T-QUICK-261212-01 | Repudiation / D | events folder frame writes | low | accept | Change only reduces redundant local file writes; no new external surface, no auth/input-trust change. |
| T-QUICK-261212-SC | Tampering | package installs | n/a | accept | No package-manager installs in this plan. |
</threat_model>

<verification>
- dotnet build newdetector.csproj succeeds with 0 errors.
- dotnet test tests/NewDetector.Detection.Tests/NewDetector.Detection.Tests.csproj shows no failures beyond the 3 pre-existing ImageDiff baseline failures.
- Behavioral check (manual, per user): at the none->bad transition, consensus evidence frames are written once; while consensus continues on the same bad animal, no consensus frames are written.
</verification>

<success_criteria>
- Consensus-labeled frames are emitted only at the none->bad consensus transition, not on every bad-animal frame.
- Ongoing per-frame event photos continue to be written as before.
- Solution builds; no new test regressions beyond the documented 3-failure baseline.
</success_criteria>

<output>
Create `.planning/quick/261212-jfq-in-my-newdetector-application-the-logic-/261212-jfq-SUMMARY.md` when done
</output>