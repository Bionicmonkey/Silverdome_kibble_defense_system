---
phase: 03-web-compatibility-prompt-testing
verified: 2026-12-18T05:08:25Z
status: human_needed
score: 11/11 must-haves verified
covered_files:
  - ".planning/phases/03-web-compatibility-prompt-testing/03-01-PLAN.md"
  - ".planning/phases/03-web-compatibility-prompt-testing/03-01-SUMMARY.md"
  - ".planning/phases/03-web-compatibility-prompt-testing/03-02-PLAN.md"
  - ".planning/phases/03-web-compatibility-prompt-testing/03-02-SUMMARY.md"
  - "README.md"
covered_digest: "v4:sha256:a368b8cbe58adef42e78044988d7052f58620cc531b39b9a40f6c14aa8a2dc65"
behavior_unverified: 0
overrides_applied: 0
re_verification: false
human_verification:
  - test: "Browser visual check of the timeline + dashboard (harvested from 03-01 Task 2 human-check, optional garnish per D-03)"
    expected: "A renamed row (e.g. CAT (PUMPKIN)) shows the FULL label with a cat icon; a cat named e.g. Raccoon shows the cat icon (no opossum/raccoon mis-highlight); legacy rows (opossum) are unchanged with the opossum image; dashboard last-event icon is species-driven and the full label renders"
    why_human: "Browser JS evaluation of the template is not exercised by any automated test (MonitorAppweb has no JS test harness); visual appearance is always a human check per the verification rubric; ROADMAP marks this phase 'UI hint: yes'; Phase 2 verification explicitly deferred this visual confirmation to Phase 3"
  - test: "User runs the documented batcher invocation once against a hand-assembled test folder and iterates on identify_prompt.txt (harvested from 03-02 Task 2 human-check; NOT recorded as done in 03-02-SUMMARY.md)"
    expected: "The copy-only workflow works end-to-end for the user: 10-30 images copied from C:\\AnimalDetectorRoot\\events, batcher exits 0 with per-image answers in C:\\code\\quickvalidator\\results\\<runNumber>\\results.txt, and the user can edit identify_prompt.txt and re-run to iterate"
    why_human: "The invocation's machine proof exists (live smoke run 47: 2 images answered PUMPKIN, 9.6s, no FAILED), but 'the user can iterate on the prompt before naming goes live' is a human activity — the verifier cannot iterate a prompt on the user's behalf"
---

# Phase 03: Web Compatibility & Prompt Testing — Verification Report

**Phase Goal:** MonitorAppweb displays renamed events correctly alongside the legacy format, and the user can validate the identification prompt against a labeled test set before naming goes live.
**Verified:** 2026-12-18T05:08:25Z
**Status:** human_needed (all automated checks passed; 2 human/UAT items pending)
**Re-verification:** No — initial verification

## Verification Method Note (MVP-mode discrepancy surfaced)

ROADMAP.md marks this phase `Mode: mvp`, but the goal is **not** user-story formatted
(`gsd_run query user-story.validate` → `valid=false`, re-confirmed this run). The MVP-mode
"User Flow Coverage" walk-through therefore cannot be generated — there is no user story to
narrow to. This is the identical discrepancy recorded as inert in the Phase 1 and Phase 2
verifications. This verification proceeded with the standard goal-backward methodology against
the phase's 3 ROADMAP Success Criteria (the actual contract) merged with the 8 non-redundant
must-have truths from the two PLAN frontmatters. **Recommendation:** if MVP-mode UAT framing is
desired, run `/gsd-mvp-phase 3`; otherwise the `Mode: mvp` label has no effect on goal achievement.

**Verification stance:** every claim below was checked against the actual codebase (files read,
tests re-run, guard gates re-executed, smoke evidence inspected on disk) — not against SUMMARY
narrative. The phase diff scope was independently confirmed: `git diff --stat 01b060d..HEAD`
touches exactly 6 files (5 MonitorAppweb + compactor/README.md; 438 insertions, 4 deletions);
the compactor package and its tests are UNTOUCHED by this phase.

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
| --- | --- | --- | --- |
| 1 | **SC1:** Renamed events viewable in the timeline with the full label (e.g. `CAT (WHISKERS)`); legacy `<species>` events display unchanged | ✓ VERIFIED | API layer hermetically tested (TestSpeciesApiField: renamed cluster `animal` byte-identical + `species` == `cat`; legacy `opossum` unchanged; empty dir → `[]` — 13/13 pass re-run this verification); template consumption wired (timeline.html:592 `iconSource = entry.species \|\| entry.animal \|\| ''` → :593 animalLower → :594-596 regexes → :600 `getAnimalIcon(iconSource)`; `getAnimalIcon("cat")` → 🐱 confirmed at timeline.html:511); full-label render span byte-identical (guard: `entry.animal.toUpperCase()` count == 1 at :605); dashboard full-label innerHTML unchanged (:289). Browser-level visual confirmation → human item 1 (visual appearance is always human; no JS test harness exists) |
| 2 | **SC2:** Renamed events still render as single timeline clusters | ✓ VERIFIED | Behaviorally proven, not just present: TestGroupingInvariant (`cat (Alpha)` + `cat (Beta)` + legacy `cat` 60s apart on one date → 3 separate clusters, strict full-label equality — Phase 2 D-09); TestSpeciesApiField (2 images 30s apart → ONE cluster, `event_count` == 2); real-folder parity snippet re-run this verification: 2,528 events → 92 clusters, all 92 renamed (matches plan-time baseline exactly); compactor suite 190 passed includes test_realdata_lock.py gap-cap locks |
| 3 | **SC3:** The identification prompt is a standalone text file runnable against a test set via quickvalidator/ollama-batcher, iterable before naming goes live | ✓ VERIFIED | `identify_prompt.txt` exists standalone (ternary PUMPKIN/FLUFFY/NoName classifier, "organge" spelling intact, byte-identical to baseline); README documents the exact invocation (all 13+3 plan literals re-grepped this verification, all present); live smoke has durable evidence (batcher results run 47: 2 images, both answered "PUMPKIN", 9.6s — matches 03-02-SUMMARY exactly; run 44 = plan-time grounding run, 20.5s; temp smoke folder holds the two exact source images); batcher exe exists (162KB, Dec 12); Ollama reachable at 127.0.0.1:11434 with qwencritter25 pulled (re-checked this verification); quickvalidator/ byte-identical (D-04 guard). User-iteration UAT → human item 2. Warning: WR-01 documentation inaccuracy (see Anti-Patterns) |
| 4 | WEB-01 additive guarantee: `/api/events` cluster entries carry an added `species` key; `animal` and every pre-existing key byte-identical; legacy labels return unchanged from `extract_species` | ✓ VERIFIED | app.py:311 `"species": extract_species(c["animal"])` added inside the cluster_entries dict only; arm-action entries keep their shape (merged separately, no species key — confirmed in api_events source); `extract_species` no-parenthesis contract returns label verbatim (species.py:55-56; unit-tested incl. empty string + empty-prefix guard); test_events.py baseline held (35 passed / 4 known-stale — full suite 51/5 matches the pre-existing baseline exactly); legacy hermetic test asserts `animal` == `opossum` and `species` == `opossum` |
| 5 | Icon/highlight correctness: `cat (Raccoon)` gets the cat icon (no name-based mis-match); `opossum (No Name)` keeps the opossum highlight | ✓ VERIFIED | Regexes/highlight now test `iconSource` (species), not the full label: `cat (Raccoon)` → species `cat` → `/raccoon/` tested against "cat" → no match → 🐱; `opossum (No Name)` → species `opossum` → `/opossum/` match → static opossum img retained (timeline.html:594-600). Dashboard mirrors the resolution (dashboard.html:283-284 `lastAnimal.species \|\| lastAnimal.animal`). extract_species unit-tested on both marker shapes. Code-review (03-REVIEW.md) independently confirmed the fix removes a latent false positive (`cat (Opossum Pete)` no longer highlights) |
| 6 | D-01 grouping lock: grouping.py byte-identical to plan-time baseline f284d33; grouping semantics untouched | ✓ VERIFIED | `git diff --quiet f284d33 -- MonitorAppweb/MonitorApp/grouping.py` re-run this verification → exit 0; f284d33 confirmed ancestor of HEAD; phase diff (01b060d..HEAD) contains no grouping.py entry; species derivation is a new pure module (species.py, zero imports) that never feeds grouping |
| 7 | D-11 marker survival: `(UnNamed)` and `(No Name)` survive normalization, resolve to species `cat`/`opossum`, and stay distinct | ✓ VERIFIED | TestMarkerSurvival asserts byte-identical animal labels + correct species + non-conflation (passes); real-folder parity snippet asserts non-empty species on every renamed cluster (92/92) |
| 8 | D-05 documentation fidelity: every README contract claim traces to verified code (return contract, vote mechanics, sanitization limits, failure modes) | ✓ VERIFIED (warning: WR-01) | Citations spot-verified against source this run: Program.cs 44-48 (empty-folder exit 1 + "No JPG files found in:"), 51-52 (results root C:\code\quickvalidator\results), 74-78 (per-image FAILED catch), 137-142 (--folder/--prompt/--model), 221-225 (run-number, no locking), 279 (hardcoded http://127.0.0.1:11434/api/chat); identify.py:102 `threshold = (len(raw_names) // 2) + 1`, :117 `count >= threshold`, :273-278 (only non-None responses appended); config.py:161-174 resolve_prompt_file (config-dir-relative); naming.py:32 MAX_NAME_LENGTH = 64; compactor.json:11 + config.py:58 `prompt_file` default `identify_prompt.txt` (the TEST-01 compactor-side mapping is real in code, not just documented). **WR-01 deviation:** README:14 and :72 state the threshold basis as "probes_sent" and "exactly threshold ... win" — the code computes over responses RECEIVED and uses `>=`. Warning-level; see Anti-Patterns |
| 9 | D-04 batcher as-is: quickvalidator/ (C# + .bat) untouched; README documents the inline `--prompt` paste and the hardcoded LOCAL endpoint without implying any endpoint option | ✓ VERIFIED | `git diff --quiet f284d33 -- quickvalidator/` → exit 0 (re-run); README:40 explicitly states the batcher "offers no endpoint option" and separates the compactor's LAN default (192.168.1.186:11434) as a different surface; no prompt-file flag exists or is claimed |
| 10 | Live smoke proof: the documented invocation runs end-to-end against real event images (exit 0, per-image answers, no FAILED) | ✓ VERIFIED (durable artifact evidence) | Batcher results run 47 on disk: results.txt = 2 images processed, both `"PUMPKIN"`, total 9.6s — exactly the 03-02-SUMMARY claim; run 44 = the plan-time grounding run (20.5s) also on disk; temp smoke folder `compactor-prompt-smoke-03-02` holds the two exact source images (copy, not move — sources still in events/). Verifier did NOT re-invoke the batcher (would mutate the results dir + exceed the 10s spot-check budget); preconditions re-verified live instead: exe present, Ollama reachable, qwencritter25 pulled |
| 11 | D-06 prompt-file lock: identify_prompt.txt never rewritten; documented exactly as shipped | ✓ VERIFIED | `git diff --quiet f284d33 -- compactor/identify_prompt.txt` → exit 0 (re-run); content confirmed = ternary PUMPKIN/FLUFFY/NoName classifier incl. the "organge" spelling, matching README:25's description |

**Score:** 11/11 truths verified (0 present, behavior-unverified)

### Required Artifacts

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `MonitorAppweb/MonitorApp/species.py` | `extract_species(label)` pure helper, ≥25 lines, no imports | ✓ VERIFIED | 63 lines (review count); zero imports; WHY-docstring per grouping.py convention; contract guards at :55-60; blob 66b1ccc; working tree clean vs HEAD |
| `MonitorAppweb/MonitorApp/app.py` | `species` field on /api/events cluster entries | ✓ VERIFIED | Import :30, key :311; additive only (diff +5 lines); arm entries untouched; blob ab02e41 |
| `MonitorAppweb/MonitorApp/templates/timeline.html` | icon/highlight via `entry.species` with legacy fallback (`iconSource`) | ✓ VERIFIED | :592-600 species-fed; `iconSource` count = 3; render span :605 unchanged (guard count = 1); arm branch (`entry.type === 'arm'`) precedes icon logic; blob 533c13e |
| `MonitorAppweb/MonitorApp/templates/dashboard.html` | refreshLastEvent species-fed icon/opossum with legacy fallback | ✓ VERIFIED | :283-284 `lastAnimal.species \|\| lastAnimal.animal`; `lastAnimal.species` count = 2; full-label innerHTML :289 unchanged; blob f9258ae |
| `MonitorAppweb/tests/test_species.py` | D-03 suite: TestExtractSpecies, TestSpeciesApiField, TestGroupingInvariant, TestMarkerSurvival, ≥120 lines | ✓ VERIFIED | 286 lines; 4 classes; 13 tests — re-run this verification: **13 passed in 0.12s**; mirrors test_events.py conventions (tempfile + monkeypatch); blob 75d23bb |
| `compactor/README.md` | `## Prompt development` section: contract, invocation, wiring, folder guidance, edge cases; plan gate `min_lines: 100` | ⚠️ VERIFIED (warning: min_lines proxy unmet) | All five subsections present; all 16 plan literals pass; citations verified accurate (WR-01 exception). **78/79 lines < the plan's `min_lines: 100` numeric proxy** — content-complete against every functional acceptance criterion in 03-02-PLAN, so classified WARNING not STUB; the numeric gate was a plan-time estimate and was not flagged by the executor or the review. Neither 03-SUMMARY nor 03-REVIEW noted the miss |

### Key Link Verification

| From | To | Via | Status | Details |
| ---- | -- | --- | ------ | ------- |
| species.py | app.py | `api_events` calls `extract_species` per cluster | ✓ WIRED | Import :30; call :311; grep count = 1 |
| app.py | timeline.html | `/api/events` JSON `entry.species` → iconSource block in renderEvents | ✓ WIRED | :592 consumes `entry.species` with `\|\| entry.animal` fallback; species flows through animalLower/regexes/getAnimalIcon |
| app.py | dashboard.html | `/api/events` JSON → refreshLastEvent species consumption | ✓ WIRED | :283-284 consume `lastAnimal.species`; full label still rendered :289 |
| README.md | identify.py | vote/sentinel/prompt-loading claims cite majority_vote / NO_NAME_SENTINELS / load_prompt_text | ✓ WIRED | All three cited locations verified accurate in source (WR-01 basis-label exception noted in truth 8) |
| README.md | naming.py | sanitization limits cite sanitize_name / MAX_NAME_LENGTH | ✓ WIRED | MAX_NAME_LENGTH = 64 at naming.py:32; sanitize_name behavior matches README:19-23 |
| README.md | quickvalidator/ollama-batcher/Program.cs | invocation/endpoint/results facts cite ParseArgs, hardcoded endpoint, results dir | ✓ WIRED | All six cited Program.cs line ranges verified verbatim this run |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
| -------- | ------------- | ------ | ------------------ | ------ |
| /api/events `species` field | `extract_species(c["animal"])` | real events dir via enumerate_events → group_events (config.EVENTS_DIR = C:\AnimalDetectorRoot\events) | Yes — 2,528 live files, 92/92 renamed clusters carry non-empty species | ✓ FLOWING |
| timeline icon/highlight | `iconSource` ← `entry.species` | live /api/events JSON | Yes — species derived per request from real filenames; no static fallback in the live path | ✓ FLOWING |
| dashboard last-event icon | `lastAnimal.species \|\| lastAnimal.animal` | live /api/events JSON | Yes — same source; fallback engages only for legacy/arm shapes | ✓ FLOWING |
| README documented invocation | batcher exe + identify_prompt.txt + local Ollama | filesystem + live Ollama service | Yes — smoke run 47 answered both images through qwencritter25; preconditions re-verified live | ✓ FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| -------- | ------- | ------ | ------ |
| Phase's own D-03 suite | `pytest MonitorAppweb/tests/test_species.py -q` | **13 passed** in 0.12s | ✓ PASS |
| MonitorAppweb full suite (one run) | `pytest MonitorAppweb/tests/ -q` | 51 passed / 5 failed — the 5 are the exact pre-existing stale failures (baseline confirmed; review IN-08; NOT phase regressions) | ✓ PASS (no regression) |
| Compactor suite (Phases 1-2 regression lock) | `pytest tests/ -q` | **190 passed** in 19.75s | ✓ PASS |
| Real-folder grouping parity (D-03a) | plan's snippet via compactor venv | `real-folder grouping OK: 2528 events, 92 clusters, 92 renamed` — matches plan-time baseline exactly | ✓ PASS |
| D-01 grouping lock | `git diff --quiet f284d33 -- .../grouping.py` | exit 0 | ✓ PASS |
| D-04 quickvalidator lock | `git diff --quiet f284d33 -- quickvalidator/` | exit 0 | ✓ PASS |
| D-06 prompt-file lock | `git diff --quiet f284d33 -- compactor/identify_prompt.txt` | exit 0 | ✓ PASS |
| WEB-02 render guard | `grep -c "entry.animal.toUpperCase()" timeline.html` | 1 | ✓ PASS |
| README literal chains | Task 1 (13 literals) + Task 2 (3 literals) grep chains | all present, all chains exit 0 | ✓ PASS |
| Live events dir state | `ls events/*.jpg \| wc -l` + marked-file grep | 2,528 jpgs; 2,528 contain " (" (all marked) | ✓ PASS |
| Ollama precondition | `curl -m 5 http://127.0.0.1:11434/api/tags` | reachable; qwencritter25 present in model list | ✓ PASS |
| Batcher smoke | durable evidence: results run 47 (2× PUMPKIN, 9.6s) + run 44 (plan-time, 20.5s) + temp folder with exact source images | matches SUMMARY claims verbatim | ✓ PASS (evidence-based; not re-invoked — see Probe Execution) |
| Phase commit reachability | `git merge-base --is-ancestor` for ddfa5eb, 2056a22, d184ed8 | all reachable from HEAD (master) | ✓ PASS |

### Probe Execution

No `scripts/*/tests/probe-*.sh` conventions exist in this repo, and the phase declares no probe
scripts. The phase's live-smoke gate was NOT re-invoked by the verifier: re-running would mutate
state outside the repo (a new batcher results dir) and could exceed the 10s spot-check budget on
cold model load. Instead the smoke was verified through its durable artifacts (results.txt runs 44
and 47 on disk, matching both the plan-time grounding run and the execution-run claim to the
second) plus live re-verification of every precondition (exe, Ollama reachability, qwencritter25
pull, source images present and unmutated in events/).

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
| ----------- | ---------- | ----------- | ------ | -------- |
| WEB-01 | 03-01 | MonitorAppweb supports renamed `<species> (<name>)` format alongside existing `<species>` (additive; existing behavior preserved) | ✓ SATISFIED | Additive `species` key (app.py:311); legacy verbatim contract (unit + hermetic tests); test_events baseline 35/4 held; compactor 190 held; guards green |
| WEB-02 | 03-01 | Web app renders the full label (e.g. `CAT (WHISKERS)`) for renamed events | ✓ SATISFIED | Full-label render paths byte-identical (both guard gates); API returns full labels (hermetic tests assert `animal` == `cat (Mr Whiskers)` etc.); icons now species-correct (truth 5). Browser-level visual confirmation pending (human item 1) |
| TEST-01 | 03-02 | Identification prompt is a standalone text file usable by both compactor and ollama-batcher/quickvalidator | ✓ SATISFIED | identify_prompt.txt standalone + byte-identical (D-06 guard); compactor-side mapping real in code (compactor.json:11 `prompt_file`, config.py:58 default, resolve_prompt_file config-dir-relative); batcher-side mapping documented + smoke-proven (inline `--prompt` paste); neither tool modified |
| TEST-02 | 03-02 | A way exists to run the prompt against a test set of event images via quickvalidator/ollama-batcher to validate it | ✓ SATISFIED | README invocation section (all literals); durable smoke evidence (run 47: exit-class success, 2 per-image answers, no FAILED); preconditions live-verified; WR-01 documentation inaccuracy noted as warning (does not block the capability — the invocation runs; the primary return contract is accurate) |

**Orphaned requirements:** None. REQUIREMENTS.md maps exactly WEB-01, WEB-02, TEST-01, TEST-02 to
Phase 3; all four appear in PLAN frontmatter (`requirements:` fields) and all four are marked
Complete in the traceability table. Cross-check: 0 IDs missing in either direction.

### Decision Coverage (03-CONTEXT.md D-01 … D-06)

| Decision | Honored? | Evidence |
| -------- | -------- | -------- |
| D-01 minimal additive change; grouping untouched | ✓ | grouping.py byte-identical (guard re-run); diff adds 5 lines to app.py, 2+2 to templates; full-label renders unchanged |
| D-02 server-side pure species helper (new module) | ✓ | species.py — new module, pure, zero imports; exposed as additive API field |
| D-03 pytest regression suite (a-d coverage) | ✓ | 13 tests in 4 classes mirroring test_events.py conventions; (a) real-folder parity re-run clean; (b) legacy tests; (c) renamed-parse tests; (d) marker-survival tests |
| D-04 batcher used AS-IS | ✓ | quickvalidator/ byte-identical; no prompt-file flag; README documents paste-into-`--prompt` + hardcoded local endpoint |
| D-05 code-faithful documentation | ✓ (warning) | All citations verified accurate except WR-01 (threshold basis at README:14/:72 says "probes_sent"; code uses responses received, identify.py:102/:273-278, and `>=` not "exactly", identify.py:117) |
| D-06 identify_prompt.txt never rewritten | ✓ | Byte-identical to baseline; documented as-is incl. "organge" |

### Prohibitions (must_haves.prohibitions — judgment tier)

All four prohibitions were declared `status: unresolved, verification: judgment` in the plans
(spec-less probe fallback). Each has incidental mechanical coverage that this verification
re-executed; per protocol these verdicts are NON-AUTHORITATIVE (LLM-judge) and carry a
**human review recommended** flag — they are folded into the human_needed UAT routing rather
than silently passed.

| # | Prohibition | Verdict | Mechanical evidence re-run this verification |
| --- | ----------- | ------- | -------------------------------------------- |
| P1 (03-01) | MUST NOT strip/mutate the parenthetical name from any grouping/display label; species is a derived selector only | honored (non-authoritative — human review recommended) | grouping.py byte-identical; hermetic tests assert `animal` byte-identical with `species` added; TestGroupingInvariant proves no merge leakage |
| P2 (03-01) | MUST NOT alter the full-label render paths (timeline `entry.animal.toUpperCase()` span; dashboard innerHTML line) | honored (non-authoritative — human review recommended) | timeline guard count == 1; dashboard :289 visually confirmed unchanged; phase diff touches only icon lines (review-verified) |
| P3 (03-02) | MUST NOT modify quickvalidator/ollama-batcher; no prompt-file flag | honored (non-authoritative — human review recommended) | `git diff --quiet f284d33 -- quickvalidator/` exit 0 |
| P4 (03-02) | MUST NOT rewrite identify_prompt.txt | honored (non-authoritative — human review recommended) | `git diff --quiet f284d33 -- compactor/identify_prompt.txt` exit 0 |

### Regression Check (Phases 1-2 deliverables)

| Prior deliverable | Check | Result |
| ---------------- | ----- | ------ |
| Phase 1 grouping seam (GROUP-01/02/03) | grouping.py byte-identical to f284d33; compactor suite (incl. test_seam.py, test_parity.py) | ✓ INTACT — 190 passed; seam untouched |
| Phase 2 atomic pipeline (CULL/IDENT/IDEM) | compactor package + tests UNTOUCHED by phase diff (01b060d..HEAD); live events dir still 2,528 files, all marked | ✓ INTACT |
| Phase 2 D-09 cluster semantics | TestGroupingInvariant + real-folder 92/92 renamed clusters | ✓ INTACT |
| Phase 2 D-11 markers | TestMarkerSurvival; live dir markers distinct | ✓ INTACT |
| Phase 2 D-08 prompt file | identify_prompt.txt byte-identical | ✓ INTACT |
| Phase 1 D-05 EVENTS_DIR topology | real-folder snippet reads C:\AnimalDetectorRoot\events (2,528 files) | ✓ INTACT |

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| ---- | ---- | ------- | -------- | ------ |
| compactor/README.md | 14, 72 | **WR-01 (phase-introduced):** vote threshold basis misstated — "probes_sent // 2 + 1" and "exactly threshold ... win" vs actual `len(raw_names) // 2 + 1` over responses RECEIVED (identify.py:102, :273-278 filter non-None) and `count >= threshold` (identify.py:117) | ⚠️ Warning | Misleads prompt iteration only in the probe-failure corner (e.g. 3 sent / 1 failed → threshold applies to 2 survivors, both must match — README's "2-of-3" implies a dissenter is tolerated). The primary return contract (name-only / NoName / entire response is the vote) is accurate; the documented invocation works. **Suggested 2-line fix** (from 03-REVIEW.md WR-01): basis = responses received; winner = `>= threshold`. Disposition: open (03-REVIEW-DISPOSITION.md) |
| compactor/README.md | — | Plan gate `min_lines: 100` unmet (78/79 lines delivered) | ⚠️ Warning | Numeric proxy only — every functional acceptance criterion in 03-02-PLAN is met (all literals, five subsections, verified citations, smoke proof). Not a stub. Neither SUMMARY nor review flagged the miss; recorded here for audit completeness |
| MonitorAppweb templates | timeline.html:605, dashboard.html:289 | WR-02 stored-XSS vector (unescaped `entry.animal` → innerHTML) — **pre-existing**, phase touched adjacent lines only | ⚠️ Warning (pre-existing) | Not phase-introduced (review-verified; diff_base identical). Triage recommended in a follow-up; out of Phase 3 scope per D-01 |
| MonitorAppweb timeline.html | 815-818, 641-656 | WR-03 stale polling diff / WR-04 viewer-closes-on-restore — **pre-existing** | ⚠️ Warning (pre-existing) | Not phase-introduced (polling block outside the diff). Degrades the display the species field feeds; triage recommended |
| (phase source files) | — | TBD/FIXME/XXX/TODO/HACK/PLACEHOLDER scan across all 6 changed files | ✓ Clean | No debt markers; no empty-implementation or hardcoded-data stub patterns |
| Review info items | — | IN-01..IN-08 (duplicate getAnimalIcon, unused `import os` test_species.py:11, fixture comment inaccuracy, inline temp-dir cleanup, missing trailing newlines, coverage gaps, walrus shadow, red-suite signal erosion) | ℹ️ Info | Carried from 03-REVIEW.md; none block the phase goal; IN-08 (5 stale MonitorAppweb failures) erodes future regression signal — recommend fixing before Phase 4 work |

### Human Verification Required

### 1. Browser visual check — renamed-event timeline + dashboard display

**Test:** Start MonitorAppweb, open the timeline. Confirm: (a) a renamed row (e.g. `CAT (PUMPKIN)`) shows the FULL label with a cat icon 🐱; (b) a legacy row (e.g. `OPOSSUM`) is unchanged with the opossum image; (c) a hypothetical `cat (Raccoon)` would show the cat icon, not a raccoon highlight (check the live `cat (UnNamed)` rows render as cats); (d) the dashboard's last-event panel shows the species-driven icon with the full label.
**Expected:** As above — full labels render identically to pre-phase behavior; icons resolve from species.
**Why human:** No automated test evaluates the templates' JavaScript (MonitorAppweb has no JS test harness); visual appearance is always a human check per the verification rubric; ROADMAP marks this phase `UI hint: yes`; Phase 2's verification explicitly deferred this visual confirmation to Phase 3. All programmatic layers are proven (hermetic API tests + wiring guards + render-preservation guards + unit-tested species contract), so this is confirmation, not doubt — harvested from the 03-01 Task 2 `<human-check>` (optional garnish per D-03).

### 2. User prompt-iteration run (the real TEST-02 workflow)

**Test:** Assemble a hand-picked test folder (10-30 images copied — never moved — from `C:\AnimalDetectorRoot\events`), run the README's documented batcher invocation once, then edit `identify_prompt.txt` (e.g. swap in a roster-style prompt) and re-run to iterate.
**Expected:** Batcher exits 0 with per-image answers in `C:\code\quickvalidator\results\<runNumber>\results.txt`; the user can iterate the prompt and see answers change; source events folder is never mutated.
**Why human:** The invocation's machine proof is complete (smoke run 47: 2 images answered PUMPKIN, 9.6s, no FAILED; preconditions re-verified live), but "the user can validate the prompt and iterate on it before naming goes live" is the phase goal's user-activity clause — only the user can perform and judge it. Harvested from the 03-02 Task 2 `<human-check>`; 03-02-SUMMARY does not record it as performed.

### Fingerprint Scope Note

The covered-files fingerprint (frontmatter above) is the authoritative `verification.fingerprint`
output, copied verbatim. The five MonitorAppweb implementation files **cannot be included**: the
fingerprint tool rejects paths that escape the project root (`C:/AnimalDetectorRoot/compactor`),
from either root — the same constraint Phases 1-2 worked under (their covered_files lists also
contain no MonitorAppweb entries despite touching them). Supplementary evidence for those five
files is recorded instead: all five are committed (ddfa5eb, 2056a22), working tree clean vs HEAD,
blob hashes — species.py `66b1ccc`, app.py `ab02e41`, timeline.html `533c13e`, dashboard.html
`f9258ae`, test_species.py `75d23bb` — and the phase diff scope was independently confirmed
(6 files, 438 insertions, 4 deletions; compactor package untouched).

### Gaps Summary

**None.** All 3 ROADMAP Success Criteria and all 8 plan-level must-have truths are VERIFIED with
re-executed behavioral evidence: the web slice is hermetically tested (13/13), wired (all 6 key
links), data-flowing (2,528 real files → 92 species-correct clusters), and locked (grouping.py,
quickvalidator/, identify_prompt.txt all byte-identical to baseline); the prompt-testing slice is
documented (16/16 literals, citations verified) and smoke-proven (durable results artifacts
matching the SUMMARY claims to the second). Phases 1-2 deliverables regress-check clean
(190 compactor tests; 51/5 MonitorAppweb baseline held exactly). The phase goal is achieved.

**Status is `human_needed`, not `passed`, solely because of the 2 UAT items above** (browser
visual confirmation — inherently human per the rubric and deferred to this phase by Phase 2; and
the user's own prompt-iteration run — the goal's user-activity clause, not recorded as performed).
Both are confirmations of programmatically-proven mechanisms, not open questions about the code.

**Warnings carried forward (non-blocking):** WR-01 (2-line README threshold-basis fix
recommended), README min_lines proxy miss (content-complete), pre-existing WR-02/03/04 +
IN-01..IN-08 (triage recommended; IN-08's red-suite signal erosion is the most urgent for future
phases). All 12 review findings remain `open` in 03-REVIEW-DISPOSITION.md.

---

_Verified: 2026-12-18T05:08:25Z_
_Verifier: Claude (gsd-verifier)_
