---
phase: 06
plan: 06-PLAN.md
completed: true
wave_count: 3
plans_complete: 1/1
---

## Phase 6 Summary: Quality Improvements and Build Flexibility

### Wave 1 — Critical Bug Fixes (IMPR-02, IMPR-03)

**01-Config defaults corrected:** Fixed `DiffThresholdPercent` default from 0.1 to 0.2 in `DetectionConfig`, and `WaitAfterMoveSeconds` default from 15 to 8 in `ArmConfig`. All other DetectionConfig defaults verified correct (ScaleMaxWidth=800, ResizeCompareDims=[160,120], RgbDeltaThreshold=120, ForceFreshIntervalSeconds=60).

**02-ArmController constant fixed:** Updated `DefaultWaitAfterMoveSeconds` from 10.0 to 8.0 to match the corrected config default — both now synchronized at 8 seconds.

### Wave 2 — Runtime Behavior Improvements (IMPR-04, IMPR-01)

**03-Post-detection loop delay:** Added conditional loop sleep — 5 seconds after animal detection (prevents rapid-fire detection on still-present animals), 1 second for no-animal consensus. Implemented via `sleepMs` variable based on `result.WasSkipped` and `result.Animals` content.

**04-Consensus history images for opossum:** Added rolling `_imageBuffer<(DateTime, byte[])>` with capacity 2 to DetectionEngine. Frames stored after consensus resolution when result != "none". `DrainConsensusFrames()` provides thread-safe drain-and-clear. Opossum detection in Program.cs triggers flushing of prior 2 consensus frames to events folder with "consensus" in filename.

### Wave 3 — Build Infrastructure (IMPR-05)

**05-Dual-target builds:** Changed `RuntimeIdentifier` from single `linux-arm64` to multi-target `win-x64;linux-arm64`. Added conditional OpenCvSharp4 runtime packages: `OpenCvSharp4.runtime.win` for Windows, `Citms.OpenCvSharp4.runtime.linux-ubuntu20.04-arm64` for Linux.

### Issues Encountered
- None — all changes compiled cleanly across all waves.

### Requirements Met
- [x] IMPR-01: Consensus history images output when opossum detected
- [x] IMPR-02: DiffThresholdPercent default = 0.2 (verified all DetectionConfig defaults)
- [x] IMPR-03: Arm wait time = 8 seconds (config + constant synchronized)
- [x] IMPR-04: Post-detection loop delay — 5s on animal, 1s on no-animal
- [x] IMPR-05: Dual-target builds for win-x64 and linux-arm64
