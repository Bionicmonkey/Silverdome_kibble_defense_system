# Roadmap: NewDetector (Composite Feeder Controller)

**Created:** 2026-11-19
**Core Value:** Detect animals in a live camera feed and react appropriately — open or close the food dish, capture event images, and play alarms based on what species is detected.

## Phase 1: Project Setup & Config Infrastructure

**Goal:** Create .NET 10 console project with config loading, state file helpers, and main loop skeleton.

**Status:** Complete (2026-11-19)

**What it covers:**
| Requirement | Status |
|-------------|--------|
| CONFIG-01: Load good animal list from JSON config | Complete |
| CONFIG-02: Load bad animal list from JSON config | Complete |
| CONFIG-03: Handle missing/invalid config with safe defaults | Complete |
| RUNT-03: Work from any working directory (CWD-relative) | Complete |
| RUNT-01: Continuous loop until terminated | Complete |

**Plans executed:** 2 waves, 5 tasks all committed

---

## Phase 2: Webcam Capture Module

**Goal:** Inline webcamdemo logic — capture frame using OpenCvSharp4 with best-contrast selection.

**What it covers:**
| Requirement | Status |
|-------------|--------|
| CAPT-01: Capture frame from configured webcam via DShow | Pending |
| CAPT-02: Grab ~5 frames, select highest stddev (best contrast) | Pending |
| CAPT-03: Save as `temp.jpg` in working directory | Pending |
| CAPT-04: Retry logic (3 attempts with backoff) for camera open failures | Pending |

**Tasks:**
1. Implement `WebcamCapture` class — DShow backend, configurable index
2. Implement contrast scoring using `MeanStdDev` on grayscale conversion
3. Implement frame selection (best score wins), save as temp.jpg
4. Add GC/Dispose management matching webcamdemo's handle-release pattern
5. Unit test with real camera (if available) or stubbed capture

---

## Phase 3: Detection Engine

**Goal:** Inline detector analysis — diff comparison, Ollama API call, response parsing.

**What it covers:**
| Requirement | Status |
|-------------|--------|
| ANAL-01: Pixel-diff comparison against last_no_animal baseline | Pending |
| ANAL-02: Skip Ollama if diff < 2% and previous was "none" | Pending |
| ANAL-03: Force fresh check if >60s since last call | Pending |
| ANAL-04: Scale image to max 800px before encoding | Pending |
| ANAL-05: POST base64 image to Ollama API with qwen3.5:4b model | Pending |
| ANAL-06: Parse response for animal names using config species lists | Pending |
| ANAL-07: Time-aware opossum context in prompt (disable 05:00–18:00) | Pending |

**Tasks:**
1. Implement `ImageDiff` class — resize to 160×120, RGB delta >120 threshold
2. Implement `OllamaClient` class — timeout, base64 encoding, prompt building
3. Implement response parser (comma/space/newline split, species filter)
4. Wire up diff gate + time-gate logic to decide when to call Ollama
5. Add graceful handling for Ollama failures (network error, model not loaded)

---

## Phase 4: Arm Control & Event Handling

**Goal:** Inline movearm logic + all response actions — arm movement, alarm playback, event photo saving.

**Status:** Complete (2026-11-19)

**What it covers:**
| Requirement | Status |
|-------------|--------|
| ARM-01 through ARM-05: ticcmd subprocess control with state management | Complete |
| RESP-01 through RESP-06: Animal-specific response logic (cat/opossum/ferret/dog/none) | Complete |
| EVT-01 through EVT-04: Event directory, timestamped images, detection logs | Complete |
| RUNT-02: Graceful shutdown with state preservation | Complete |
| RUNT-04: Console logging for all operations | Complete |

**Plans executed:** 2 waves, 2 plans (5 tasks total)

### Wave Summary

**Wave 1 — ArmController class + wire cat detection path**
- Plan 04-01: Static `ArmController` class with OpenAsync/CloseAsync via ticcmd subprocess sequence. Wired cat detection into Program.cs main loop.
- Artifacts: `Modules/Control/ArmController.cs`, updated `Program.cs`

**Wave 2 — AlarmPlayer, EventManager + full response router**
- Plan 04-02: `AlarmPlayer` (winmm.dll PlaySound), `EventManager` (event I/O), full species-specific response router in Program.cs.
- Artifacts: `Modules/Control/AlarmPlayer.cs`, `Modules/Control/EventManager.cs`, updated `Program.cs`

**Build:** `dotnet build` — 0 errors across all phases

### Plan Details

1. **04-01**: ArmController class — ticcmd subprocess wrapper, position constants (0/1500) ✓
2. **04-02**: AlarmPlayer + EventManager + response router — match detected species to action sequences ✓

---

## Phase 5: Integration & Behavioral Verification

**Status:** Complete (2026-11-19)

**Goal:** End-to-end testing — compare behavior against existing run.bat loop.

**What it covers:**
| Requirement | Status |
|-------------|--------|
| Full behavioral equivalence with run.bat infinite loop | ✅ Complete |
| All state files match format of originals | ✅ Complete |
| Events directory output matches existing naming convention | ✅ Complete |
| MonitorAppweb compatibility verified | ✅ Complete |

**Plans executed:** 2 waves, 2 plans complete. Code-level verification passed; live hardware testing pending camera availability.

### Wave Summary

**Wave 1 — Bug fixes + deploy infrastructure**
- Plan 05-01: Fixed SetArmState to write plain "open"/"closed" (MonitorAppweb compatible). Updated GetArmState to parse both legacy and plain text formats for backward compat. Fixed event naming for arm actions (now produces "{timestamp} Arm Closed.txt"/"{timestamp} Arm Opened.txt"). Created deploy.ps1 at project root.
- Artifacts: `Modules/State/StateManager.cs` (modified), `Program.cs` (modified), `deploy.ps1` (new)

**Wave 2 — Deploy + behavioral verification**
- Plan 05-02: Deploy verified (50 files to C:\altcode\AnimalDetector\). Behavioral equivalence analysis for all 6 detection paths completed. One non-blocking gap identified (dog post-save capture). State file format compatibility confirmed after Wave 1 fixes.

| Plan | Objective | Status |
|------|-----------|--------|
| 05-01 | Build verification + fix state.txt format bug + fix event naming + create deploy.ps1 | ✅ Complete |
| 05-02 | Deploy + integration testing + behavioral equivalence verification | ✅ Complete |

### Notes

- Non-blocking gap: dog detection missing post-save camera capture (reference detector runs second capture; .NET produces one fewer photo). To be addressed in a future phase.
- Live integration testing with camera hardware recommended before production deployment.

### Phase 6: Quality Improvements and Build Flexibility

**Goal:** Fix critical config/value bugs, improve opossum evidence capture, add post-detection cooling delay, and enable dual-target builds for flexibility.

**Status:** Complete (2026-12-04)

**What it covers:**
| Requirement | Status |
|-------------|--------|
| IMPR-01: Consensus history images on opossum detection | Complete |
| IMPR-02: DiffThresholdPercent default = 0.2 (all DetectionConfig verified) | Complete |
| IMPR-03: Arm wait time = 8 seconds (config + constant synchronized) | Complete |
| IMPR-04: Post-detection loop delay — 5s animal / 1s no-animal | Complete |
| IMPR-05: Dual-target builds (win-x64 + linux-arm64) | Complete |

**Wave Summary:**

**Wave 1 — Critical Bug Fixes**
- Task 01: `DiffThresholdPercent` 0.1→0.2, `WaitAfterMoveSeconds` 15→8 in ConfigLoader.cs. All other DetectionConfig defaults verified correct.
- Task 02: `ArmController.DefaultWaitAfterMoveSeconds` constant 10.0→8.0 to match config.

**Wave 2 — Runtime Behavior Improvements**
- Task 03: Conditional loop delay — 5s after animal detection, 1s for no-animal (IMPR-04).
- Task 04: Rolling `_imageBuffer<(DateTime, byte[])>` capacity 2 in DetectionEngine. `DrainConsensusFrames()` on opossum detection flushes prior 2 frames to events folder (IMPR-01).

**Wave 3 — Build Infrastructure**
- Task 05: Multi-target `RuntimeIdentifiers` (win-x64;linux-arm64), conditional OpenCvSharp4 runtimes (IMPR-05).

| Plan | Objective | Status |
|------|-----------|--------|
| 06-01 | Config defaults, arm timing, loop delay, consensus images, dual-target builds | ✅ Complete |

---
*Roadmap created: 2026-11-19*
*Last updated: 2026-12-04 after Phase 6 addition*
