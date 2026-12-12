---
phase: quick
plan: 261212-jfq
status: complete
completed: true
---

## Quick Task 261212-jfq Summary: Gate consensus-frame output on the none->bad transition

### Objective
Eliminate redundant consensus image output for bad-animal detections. Consensus evidence frames are now written ONLY at the moment the resolved consensus transitions from none -> a bad animal, and NOT on subsequent frames while the consensus continues on that same bad animal. The ongoing per-frame event photo is unchanged.

### Root cause (confirmed)
`DetectionEngine.Analyze` stored the current frame into `_imageBuffer` whenever the *resolved* consensus was non-none, and `Program.cs` drained/saved those frames on EVERY bad-animal frame. Nothing tracked the previous consensus label, so the none->bad transition was indistinguishable from continuing frames — flooding the events folder with duplicate `opossum_consensus` frames.

### Changes

**Modules/Detection/DetectResult.cs**
- Added `IsConsensusTransition` flag (default `false`) to the `DetectResult` record.

**Modules/Detection/DetectionEngine.cs**
- Added `_previousConsensus` tracking field + `_previousConsensusLock` to detect the none -> bad-animal transition.
- Changed the image-buffer fill condition from `consensus != "none"` (resolved) to `voteLabel != "none"` (raw vote label). The frames that actually contributed to the majority vote are processed while the resolved consensus is still "none", so gating on the resolved consensus would leave the buffer empty at the transition moment. The consensus voting window/threshold is unchanged.
- Set `IsConsensusTransition: true` on the returned `DetectResult` when the resolved consensus transitions none -> non-none.

**Program.cs**
- Gated the `DrainConsensusFrames()` + `SaveEventJpg(frame, "opossum_consensus")` block on `result.IsConsensusTransition`, so consensus evidence frames are written only at the none->bad transition, not on every bad-animal frame. The ongoing per-frame event photo (`SaveEventJpg(frameBytes, animal)`) in the bad-animal branch is unchanged.

### Verification
- `dotnet build newdetector.csproj`: succeeded, 0 errors (1 pre-existing CS0162 unreachable-code warning in OllamaLogger.cs, unrelated to this change).
- `dotnet test tests/NewDetector.Detection.Tests`: **Failed: 3, Passed: 5, Total: 8.** The 3 failures are exactly the documented pre-existing ImageDiff baseline (ImageDiff_EmptyBaseline_DiffReturnsZero, ImageDiff_IdenticalImages_DiffBelowThreshold, ImageDiff_ConfigurableThreshold_RespectsSetting). No NEW failures introduced; all previously-passing tests still pass.

### Requirements Met
- [x] IMPR-01: Consensus-labeled event frames written ONLY at the none->bad consensus transition; while the consensus continues on the same bad animal, no consensus frames are written — only the ongoing per-frame event photo.

### Commits
- 461ee69 fix(quick-261212-jfq): gate consensus-frame output on none->bad transition
