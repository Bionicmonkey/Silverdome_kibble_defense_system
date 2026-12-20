# Silverdome — Kibble Defense System

## Overview

first let me take a moment to explain the intention of the project and why it exists.  As many people have tried over the years I attempted to feed stray cats that have come to my porch for reasons that are complex and specific to my circumstances i am not in a place to take the cats in.  But wanting to provide them with some food seemed appropriate. However after not too long a period of time I discovered that one of my cats was SUS in fact on later examination it's an Opossum. The problem there isn't that I don't mind feeding the opossum but the opossum eats everything and i mean Literally everything meaning the cats get no food so in my circumstances not being allowed to dispatch the animal I instead endeavored to create a cat feeder which would use AI to determine what kind of animal is facing the feeder so that the feeder can intelligently allow access by a certain type of animal or even potentially a certain color or description of animal and not to other animals that way special collar or special procedure or special action on the part of the cat would be needed It would simply walk up to the feeder and gain access to food but the possum would be unable to to do that same thing.

This project is the successful completion of that project statement in a form which is recreatable by others, although I do leave the process of model fine tuning to you as that is a whole separate project worthy of its own document.  This application paired with off the shelf models such as QWEN 3.5:4b or qwen2.5vl will give you a good starting point, and then you can build a library of your own images with which to do a fine tune to acheive the same fast detection with high accuracy.

In terms of complexity this is not super complex, but involves multi-disciplinary capabilities including software engineering, AI (including model fine tuning), 3D Printing, and some light robotics.  this is certainly not a "ready for use" project where you can follow the guide blindly and expect results.  Additionally while the code is all C# console apps and python - designed so to be ready for conversion to a Raspi- type host machine - that conversion is already done in my installation: Element 1 runs on a Raspberry Pi 4B (4GB) Ubuntu host, with newdetector shipping linux-arm64 (csproj RuntimeIdentifiers win-x64;linux-arm64, Citms.OpenCvSharp4.runtime.linux-ubuntu20.04-arm64 package reference, V4L2 webcam backend, aplay audio, SIGTERM handling) while Windows (win-x64) remains supported for dev/test.  The webcam and the Pololu TIC500 robotic feeder are USB-connected to the Pi.

If you are interested in contributing, please do reach out to connect. 

IMPORTANT LICENSING NOTE - see the PolyForm NonCommercial License document in this repo which explains the NON-COMMERCIAL license granted to use this software and design.

## The Three Elements

The system is built from three interconnected parts — hardware, vision, and computation:

### 1. 3D-Printed Feeder Machine

A self-contained motorized gate mechanism printed in parts and assembled on a benchtop 3D printer. A NEMA 17 stepper motor drives a worm gear that rotates a gate arm between open and closed positions, controlled over USB by a Pololu TIC500 stepper driver. The housing encloses the electronics, protects against weather, and defends the kibble Cup via a closable lid-arm.

![Full assembly](FeederMachine/Images/Machine%20Design.jpg)

### 2. Webcam 

A standard webcam (MJPG codec — DSHOW backend on Windows, V4L2 on Linux) is opened once at startup with 3 retry attempts and 1s backoff. Each capture cycle grabs 1 probe frame to confirm the stream is active, then fires a best-of-5 burst and keeps the frame with the highest contrast — scored by grayscale standard deviation — filtering out motion blur from quick-moving animals, and writes the winner to `temp.jpg`. The main loop sleeps ~1 second between cycles when no animal is detected or the frame is skipped, and ~5 seconds after an animal detection. Each frame feeds through an image-diff gate: if the scene hasn't changed more than a configurable % (daytime and nighttime %'s are separated), the AI review is skipped entirely, saving inference time on the host machine.

### 3. Host Computer — the Brain

This is broken into 2 elements

Element 1:
Newdetector - C# application - runs continuously monitoring the camera and operating the arm as required, using the remote ollama server
MonitorAppWeb - python application - runs the web host to allow monitoring from within the local network
Compactor - python application - clears redundant images and names the cats based on a prompt that describes how to apply names based on features.

Element 1 can be hosted on any equipment, including Raspberry Pi.  In my installation this is hosted on a raspi 4b 4gb — and all three Element-1 components (newdetector, MonitorAppweb, compactor) run on that Pi/Linux server today, with the deploy scripts targeting it: `deploy-pi.bat` writes the newdetector build to the SD card mounted at `E:\AnimalDetector\`, MonitorAppweb deploys to `/opt/MonitorAppweb` on the Linux server, and the compactor stages to `E:\compactor` and runs from `~/Downloads/AnimalDetector/Compactor` on the Ubuntu machine with Events as a sibling folder.  

Element 2: 
Ollama server - runs qwencritter25 custom fine tuned model, and qwen3.5:4b standard model 

Element 2 will need access to a GPU capable of doing the inference at a rate reasonable enough that the best-of-5 burst of each capture cycle — with its ~1-second idle loop between cycles and the 3-of-5 rolling consensus — resolves before the adversary can gain access to the food.  An nvidia GPU with 8GB vram is sufficient to the task, in fact a 4GB GPU may be sufficient, since the model sits at 4.2GB in vram with 65k Q8 context, and could be reduced with lesser context quantization and size to fit into 4.  Qwen 3.5:4b simply needs to return in the timeout window and doesn't need to be generally performant since the compactor is intended to be run in daytime hours when identification isn't critical to defense, only to image capture.  

Note: while it may appear that a raspi 5 8gb could potentially do it all, the fact is the inference will be incredibly slow and while i haven't tried it, will a: not be fast enough to meet performance needs for qwencritter, and b: wont be able to load qwen3.5:4b at all.  

Further note : while qwencritter is sufficient for fast inference on a small card, if you have access to more powerful models on your video card, that can produce better results - for example, while qwencritter (based on qwen 2.5vl) cannot differentiate between a gray bengal or plain gray cat, qwen3.5 can be coerced into doing so every so carefully, and qwen4 35b-a3b can easily do so without coercion.  of course the assumption that someone would have qwen4 hosted in their home is a large one, but if you do, then the capability is there through editing the prompts and the model targets.

The element 1 computer is connected to both the webcam and the TIC500 controller via USB/serial. It runs `newdetector` (the core detection daemon), `MonitorAppweb` (a Flask dashboard for monitoring), and the `compactor` (periodic event culling and cat naming), and communicates with Ollama for vision-based animal classification — using the remote ollama server on the LAN (Element 2, at `http://192.168.1.186:11434`) rather than anything running on the host.  Because that server is self-hosted on the LAN with no cloud dependency, there is no cost barrier to this design, and use of compact yet fine tuned models delivers both speed (0.8s identification) and zero AI cost.

![Screw / gear mechanism close-up](FeederMachine/Images/screw%20mechanism.jpg)

## Projects in this Repository

Located at `C:\AnimalDetectorRoot\` — seven distinct sub-projects:

| # | Folder | Language / Stack | Purpose |
|---|--------|------------------|---------|
| 1 | **newdetector** | C# (.NET 10) | Core detection engine — webcam capture → image-diff gating → Ollama vision inference → consensus voting → arm control via Pololu TIC500. The primary daemon that runs continuously; in the current install it runs on the Raspberry Pi (linux-arm64), with Windows (win-x64) still supported for dev/test. Live configuration is `system.json` + `animals.json` (both copied to the build output); `config.json` is legacy project metadata, not live config. |
| 2 | **ollama-batcher** (inside `quickvalidator/`) | C# (.NET 10) | Batch CLI tool for offline image validation. Loads JPGs from a folder, sends them to Ollama with a custom prompt, saves structured results. Used in training / model evaluation workflows (`quickvalidator.bat` variants). |
| 3 | **MoveArm** | C# (.NET 10) | Standalone CLI for direct stepper-motor arm control via `ticcmd`. Deprecated — functionality is now embedded inside `newdetector`'s `ArmController` module, which drives `ticcmd` directly (energize → resume → position → exit-safe-start → wait → deenergize; positions open 1700 / closed 50, 15s wait per the `system.json` arm section). Kept as a reference / fallback. |
| 4 | **MonitorAppweb** | Python 3.11 + Flask | Web dashboard serving the feeder's current arm state, live camera snapshot stream, and browsable event-history timeline — now with per-cat icons (`icon_map.json` + `MonitorApp/icons/*.svg`, generic cat icon fallback, served via the `/api/events` icon field; opossum icon/photo routes preserved). Accessible from any browser on the home LAN (port 8080). Launch: `python -m MonitorApp` (`Webserver.bat` does the cd + run). Deployed to `/opt/MonitorAppweb` on the Linux server via `deploy-to-e.bat`/`.ps1`. |
| 5 | **compactor** | Python 3.11 | Periodic CLI batch transformer for the `events/` folder. Culls redundant images from multi-image events via a distance-based keep-rate curve, and identifies individual cats by name using qwen3.5:4b on the remote ollama server, renaming event images so the cat's name becomes part of the event series. Shares MonitorAppweb's event-grouping logic so culling and renaming never fragment the timeline. Runs on a schedule, not continuously, to avoid conflicting with the detector and dashboard — in the Linux install it is scheduled there via the `run-compactor.sh` launcher (Windows Task Scheduler is the dev-machine equivalent). Dry-run is the DEFAULT; `--apply` is opt-in. Configuration is `compactor.json` (single source of truth). Deploy via `compactor/deploy-to-e.bat`, which bundles the sibling MonitorAppweb source. |
| 6 | **FeederMachine** | Hardware / CAD | 3D-printed mechanical assembly — STL files for all printed parts, design photos, and a BOM with hardware source links (Pololu TIC500, Creality stepper motor, etc.). Build guide in `Readme.txt`. |
| 7 | **RunningFolder** | — | Legacy Windows test deployment — an old `newdetector.exe` build with its runtime DLLs, the `open`/`close`/`set`/`run.bat` scripts, state files, and an `events/` folder. Also the only surviving copy of the three alarm WAV files (`Cat Alarm.wav`, `Possum Alarm.wav`, `Raccoon Alarm.wav`); alarm playback is deprecated in the current install (see Good/Bad routing). |

## System Architecture (Logical Flow)

```
Webcam (DSHOW on Windows / V4L2 on Linux)
   │
   ▼
newdetector (capture → diff-gate → HTTP POST /api/chat) ──→ ticcmd (Pololu TIC500)
   │                        │
   │                        ▼
   │      Element 2: Ollama server on the LAN (http://192.168.1.186:11434/api/chat)
   │
   ▼
state.txt + events/  ← shared disk
   │
   ├────────────────────────────┐
   ▼                            ▼
MonitorAppweb                compactor
(Flask reads files →         (periodically consumes events/ —
 JSON + images over HTTP)     culls + cat-names via qwen3.5:4b)
```

### Key Shared Artifacts

- **`state.txt`** — plain-text arm state (`open` / `closed`), written by `newdetector`, read by `MonitorAppweb`.
- **`temp.jpg`** — latest captured frame, shared between `newdetector` (writer) and `MonitorAppweb` (reader for `/snapshot`).
- **`events/`** — timestamped event photos and arm-action logs, consumed by the MonitorApp timeline and periodically culled + cat-named by the **compactor**.
- **`last_no_animal.jpg`** — the diff-gate baseline, updated from `temp.jpg` on every "none" detection.
- **`last_detection_state.txt`** — the last-known detection state, reused when a frame is skipped by the diff gate.
- **`last_ollama_call.txt`** — an ISO 8601 UTC timestamp gating the 60-second force-fresh.

All state files are CWD-relative (`StateManager.cs`).

## AI Pipeline

1. **Image-diff gate** (OpenCvSharp only — no GDI+ imaging stack is referenced): `temp.jpg` is compared against the `last_no_animal.jpg` baseline — both resized to 160x120, grayscale, per-pixel absolute-difference threshold 15 (`rgb_delta_threshold`) — and the percent-of-changed-pixels is compared against 3.0% during the day (7am–6pm local) / 0.5% at night (6pm–7am local) (`system.json` `detection.diff_threshold_percent_day`/`_night`). If the scene hasn't changed beyond the threshold, the frame is skipped: the last-known state is reused, with no Ollama call and no arm action.
2. **Time gate**: force a fresh Ollama call every 60 seconds regardless of diff score, preventing stale state on long static periods (`force_fresh_interval_seconds = 60` in `system.json`).
3. **Ollama `qwencritter25`** (remote LAN server — Element 2, `http://192.168.1.186:11434`): the custom fine-tuned vision model receives the JPEG (frames scaled to max width 800, `scale_max_width`; 60s request timeout) → text prompt asking it to classify animals on the porch. (API name `qwencritter25`; the underlying GGUF model file is `qwen25vl_critter`, a.k.a. Qwen25Vl_Critter.)
4. **Response parser**: normalizes Ollama output against a species whitelist (`cat`, `dog`, `opossum`, `ferret`).
5. **Rolling consensus**: last 5 raw labels, majority rule (≥3 of 5) to prevent flickering on ambiguous frames, image capture issues, or a single incorrect identification causing issues. The first 4 detections are warm-up (the raw label is returned as-is); a tie / no-majority resolves to "none" (the safe default). Consensus evidence frames — the prior 2 non-none frames are retained and emitted as `opossum_consensus` event photos ONLY at the none→bad-animal transition (IMPR-01).  
6. **Daytime heuristic**: opossum detections between 7 am–5 pm (07:00–16:59 local) are downgraded to "cat" to remove possibility of false-positive arm closure (opossums are nocturnal). Note: there are deliberately TWO distinct daytime windows — the opossum rule (7am–5pm) and the diff-threshold window (7am–6pm); the `DetectionEngine.cs` comments say do not conflate them.

## Good Animal → Bad Animal Routing

- **None / no animal**: opens the gate arm (if the cooldown permits), updates the `last_no_animal.jpg` baseline from `temp.jpg`, and logs the detection state.
- **Good match** (the `animals.json` good list is `["cat"]` only): plays `Cat Alarm.wav` (deprecated — see below), opens the arm, and saves an event photo per detected animal (`{yyyyMMdd_HH_mm_ss} {animal}.jpg` in `events/`) plus a fresh `temp.jpg` frame.
- **Bad match** (the `animals.json` bad list is `["opossum"]`): calls `ArmController.resettimer()` on EVERY bad-detection frame, closing/re-closing the arm as needed, plays `Possum Alarm.wav` / `Raccoon Alarm.wav` (deprecated), saves event photos, and emits the `opossum_consensus` evidence frames on the none→bad transition.
- **Unknown species** (detected, but in neither list): NO arm action, saves an event file, and plays `Raccoon Alarm.wav` if the animal is a raccoon (deprecated).
- **Cooldown**: a 60-second `CloseCooldownSeconds` in `ArmController.cs` blocks the arm from OPENING (not closing) for 60s after the last close — `CloseAsync` stamps the timer, and `resettimer()` re-stamps it on every frame where a bad animal is detected, so the arm stays closed while the animal remains in view and reopens 60s after the LAST bad detection, provided the next detection is good/none and the cooldown has expired. Blocked opens are logged ("Open blocked by cooldown...").
- **WAV alarms are deprecated in the current install**: the `AlarmPlayer.cs` code remains and is still invoked (winmm `PlaySound` on Windows, `aplay` on Linux), but the three WAV files exist ONLY in `RunningFolder/` — `newdetector.csproj` copies only `animals.json` + `system.json` to the build output and no deploy script ships them, so on deployed machines every alarm logs "[AlarmPlayer] Alarm file not found" and is a no-op.

## Build & Deploy

- **newdetector — Windows dev/test**: `deploy.ps1` (Release build → win-x64 framework-dependent publish → `C:\altcode\AnimalDetector\`, copying `system.json` / `animals.json` / `config.json`). Manual alternative: `dotnet build` / `dotnet publish -r win-x64`.
- **newdetector — Raspberry Pi (linux-arm64)**: `deploy-pi.bat` (`dotnet publish -c Release -r linux-arm64` with `SelfContained=true PublishSingleFile=false` → `bin/PublishArmFull` → xcopy to the SD card mounted at `E:\AnimalDetector\`); on the Pi: `chmod +x newdetector && ./newdetector`.
- **MonitorAppweb**: `python -m MonitorApp` (Flask on `0.0.0.0:8080`; `Webserver.bat` launcher on Windows). `deploy-to-e.bat` wraps `deploy-to-e.ps1`, which stages all `MonitorApp` `*.py` + templates + icons + `icon_map.json` to `E:\MonitorAppweb` (`DEST_PATH` env override); on the Linux server the files live at `/opt/MonitorAppweb`.
- **compactor**: `deploy-to-e.bat` robocopies to `E:\compactor` (excludes `.venv` / `.planning` / `.gsd` / `.claude` / `__pycache__` / `audit.jsonl` / itself, and BUNDLES the sibling MonitorAppweb `MonitorApp` package + `pyproject.toml` because the compactor hard-imports `MonitorApp.grouping`); copy the folder to the Ubuntu machine (`~/Downloads/AnimalDetector/Compactor`, with `Events` as a sibling), then `chmod +x run-compactor.sh` — the first run bootstraps the venv (`python3 -m venv .venv && .venv/bin/python -m pip install -e MonitorAppweb -e .`). `run-compactor.sh` is a thin launcher, `compactor.json` is the single config source, dry-run is the default and `--apply` is opt-in. Dev-machine equivalent: `pip install -e .` then `python -m compactor`.
- **quickvalidator / ollama-batcher**: build with `dotnet`; `quickvalidator*.bat` (12 prompt-test variants) + `namecheck1.bat` (qwen3.5:4b `--think` with the cat-name roster prompt: DOGE, FLUFFY, EARL GRAY, PUMPKIN, NoName); `--think` / `--no-think` A/B flags. The batcher hardcodes `http://127.0.0.1:11434/api/chat` and writes results under `C:\code\quickvalidator\results`; the `.bat` wrappers point at stale `C:\code` paths — a known wart, deliberately not fixed (matches STATE.md decision D-04).
- **MoveArm**: deprecated standalone CLI (see table row 3) — `ArmController` drives `ticcmd` directly.

