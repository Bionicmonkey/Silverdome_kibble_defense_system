---
phase: 02-atomic-event-pipeline
plan: 02
subsystem: pipeline
tags: [python, ollama, vision-llm, naming, sanitization, majority-vote, retry-surface]

# Dependency graph
requires:
  - phase: 02-01
    provides: atomic per-event pass (rename-before-delete), filename-as-state idempotency, gap cap + CULL-05 guards, cat-branch sentinel seam
provides:
  - cat identification via the qwencritter25 Ollama vision model (IDENT-01/02/03/05)
  - pure name sanitizer (compactor/naming.py) — Windows filename legality
  - probe selection + majority vote + D-06 retry surface (compactor/identify.py)
  - user-provided prompt file resolution relative to the config file (D-08)
affects: [02-atomic-event-pipeline, 03-web-compatibility]

# Actuals (#2632) — pairs with the plan's `estimate` to calibrate future estimates.
# Same estimateTokens scale (chars/4 over the realized diff), never a harness token count.
actuals:
  tokens: 16397
  tasks: 3
  commits: 3

# Tech tracking
tech-stack:
  added: ["ollama>=0.6,<0.7 (official client, MIT, github.com/ollama/ollama-python)"]
  patterns: [lazy-client-construction, injection-seam-chat-callable, casefold-vote-first-casing, sentinel-mapping, fake-ollama-http-server-tests]

key-files:
  created:
    - compactor/compactor/naming.py
    - compactor/compactor/identify.py
    - compactor/identify_prompt.txt
    - compactor/tests/test_naming.py
    - compactor/tests/test_identify.py
    - compactor/tests/test_apply_cli.py
  modified:
    - compactor/compactor/pipeline.py
    - compactor/compactor/config.py
    - compactor/pyproject.toml
    - compactor/tests/test_pipeline.py
    - compactor/tests/test_no_modification.py

key-decisions:
  - "sanitize_name does NOT hyphenate spaces — deliberate deviation from the C# analog (ollama-batcher); spaces are legal in a Windows filename and D-10 asks for fidelity."
  - "Vote threshold = (probes_sent // 2) + 1: 2-of-3 for three probes, unanimity for one or two (D-13); comparison is casefold + whitespace-collapse + trim; the RECORDED name keeps the first chronological response's casing (D-10)."
  - "The test prompt's NoName sentinel maps to UnNamed via a module-level casefolded constant set (pitfall 8) — avoids a third marker string confusable with (No Name)."
  - "classify_retryable returns True only for builtin ConnectionError and httpx.TimeoutException; ResponseError and pydantic ValidationError are probe failures, never retried (D-06)."
  - "identify_event makes ONE chat() call per probe image (three calls for three probes) — a single call with three images yields one response and no majority is possible (IDENT-03)."
  - "The ollama client is constructed LAZILY inside identify_event, so importing compactor.identify never requires the package (verified with an import blocker)."
  - "Relative prompt_file resolves against the CONFIG FILE's directory, not the cwd (CompactorConfig.config_path), so the CLI works from any directory."

patterns-established:
  - "injection-seam: identify_event(chat=...) — tests inject a fake callable instead of monkeypatching module globals"
  - "fake-ollama-http-server: threading HTTP server on an ephemeral port stands in for the LAN model in subprocess CLI tests"
  - "lazy-client-construction: the external client is imported inside the function that needs it"

requirements-completed: [IDENT-01, IDENT-02, IDENT-03, IDENT-04, IDENT-05]

# Coverage metadata (#1602) — one entry per shipped deliverable.
coverage:
  - id: D1
    description: "IDENT-01: single-image cat event sends one probe; vote requires unanimity; pipeline does not crash on events smaller than probe_count"
    requirement: "IDENT-01"
    verification:
      - kind: unit
        ref: "compactor/tests/test_identify.py#TestSelectProbes::test_fewer_images_than_probe_count_returns_all"
        status: pass
      - kind: unit
        ref: "compactor/tests/test_identify.py#TestMajorityVote::test_single_response_requires_unanimity"
        status: pass
    human_judgment: false
  - id: D2
    description: "IDENT-02: cat eligibility is case-insensitive exact match on the normalized label; opossum/unknown labels get (No Name) with no LLM call"
    requirement: "IDENT-02"
    verification:
      - kind: unit
        ref: "compactor/tests/test_pipeline.py#TestIsCat"
        status: pass
      - kind: e2e
        ref: "compactor/tests/test_apply_cli.py#TestCatNamingEndToEnd::test_cat_event_named_opossum_not_called (asserts exactly 2 LLM calls — cat probes only)"
        status: pass
    human_judgment: false
  - id: D3
    description: "IDENT-03: 3 probes per cat event, 2-of-3 majority, inconsistent -> (UnNamed); vote scales to unanimity for fewer probes"
    requirement: "IDENT-03"
    verification:
      - kind: unit
        ref: "compactor/tests/test_identify.py#TestMajorityVote"
        status: pass
      - kind: unit
        ref: "compactor/tests/test_identify.py#TestIdentifyEventRetrySurface::test_one_call_per_probe_image"
        status: pass
    human_judgment: false
  - id: D4
    description: "IDENT-04: every composed filename matches EVENT_FILENAME_RE; datetime prefix byte-for-byte the original"
    requirement: "IDENT-04"
    verification:
      - kind: unit
        ref: "compactor/tests/test_pipeline.py#TestMarkedName::test_round_trip_event_filename_re"
        status: pass
      - kind: e2e
        ref: "compactor/tests/test_apply_cli.py#TestCatNamingEndToEnd (round-trip assertion on the fake-server-named files)"
        status: pass
    human_judgment: false
  - id: D5
    description: "IDENT-05: sanitize_name strips Windows-invalid set + control chars + inner parens; empty-after-sanitize is an invalid vote; MAX_NAME_LENGTH cap"
    requirement: "IDENT-05"
    verification:
      - kind: unit
        ref: "compactor/tests/test_naming.py"
        status: pass
    human_judgment: false
  - id: D6
    description: "D-06 retry surface: only connection/timeout errors retried; ResponseError and ValidationError are probe failures"
    requirement: "IDENT-01"
    verification:
      - kind: unit
        ref: "compactor/tests/test_identify.py#TestClassifyRetryable + TestIdentifyEventRetrySurface (observed call counts)"
        status: pass
    human_judgment: false
  - id: D7
    description: "D-02 fallback: every probe failed -> (UnNamed), event still culled and renamed, run does not abort"
    requirement: "IDENT-03"
    verification:
      - kind: e2e
        ref: "compactor/tests/test_apply_cli.py#TestCatNamingEndToEnd::test_cat_event_unnamed_when_server_unreachable"
        status: pass
    human_judgment: false
  - id: D8
    description: "Real-model naming against the live Ollama server (192.168.1.186:11434, v0.40.22 — reachability probed this session)"
    requirement: "IDENT-01"
    verification: []
    human_judgment: true
    rationale: "Server reachability confirmed (GET /api/version -> 200), but no destructive --apply run against the live events dir was performed in this plan; the user runs that when ready. The fake-server tests prove the client path end-to-end."

# Metrics
duration: ~37min
completed: 2026-12-17
status: complete
plan_head_before: 219c2f027839a4787d9fb4a1399515860da350e3
plan_head_after: 147eb222d38e97a7e4eca4897ff238a3dbf42d74
---

# Phase 02 Plan 02: Cat Identification & Naming — The LLM Path Summary

**Ollama vision naming with a pure sanitizer, casefold majority vote (2-of-3, first-chronological casing), D-06 retry surface, and lazy client construction — 56 new tests, 170 total passing.**

## Performance

- **Duration:** ~37 min
- **Started:** 2026-12-17
- **Completed:** 2026-12-17
- **Tasks:** 3
- **Files modified:** 11

## Accomplishments
- `compactor/naming.py` — pure `sanitize_name`: Windows-invalid set + control chars 0x00-0x1F + inner parens stripped, whitespace collapsed, trailing dots/spaces trimmed, `MAX_NAME_LENGTH=64` cap. Deliberate no-hyphenation deviation from the C# analog.
- `compactor/identify.py` — `select_probes` (D-12/D-13), `majority_vote` (casefold comparison, first-chronological casing per D-10, NoName sentinel -> UnNamed per pitfall 8), `classify_retryable` (D-06: connection/timeout only), `identify_event` (one chat call per probe, lazy client), `load_prompt_text` (D-08).
- `compactor/pipeline.py` — the cat branch calls `identify_event`; the Plan 02-01 sentinel is replaced, not restructured; the four-step pass order is unchanged (D-01).
- `compactor/config.py` — `config_path` field + `resolve_prompt_file` (relative prompt_file resolves against the config file's directory, not the cwd).
- `identify_prompt.txt` — the user's test prompt verbatim (including "organge").
- `pyproject.toml` — `dependencies = ["ollama>=0.6,<0.7"]` (D-07 pin; legitimacy gate passed).
- 56 new contract tests across test_naming.py / test_identify.py / test_apply_cli.py; full suite 170 passed.

## Task Commits

Each task was committed atomically:

1. **Task 1: package legitimacy gate** — checkpoint:human-verify (blocking-human); user approved 2026-12-17; `ollama 0.6.5` installed into the project venv. No commit of its own (its artifact is the pyproject declaration in Task 2).
2. **Task 2: identification path (tracer)** - `6bb9235` (feat)
3. **Task 3: contract tests** - `9877324` (test) + `147eb22` (test, prompt-file resolution contract)

**Plan metadata:** pending (docs: complete plan)

## Files Created/Modified
- `compactor/compactor/naming.py` - pure sanitize_name + MAX_NAME_LENGTH (created)
- `compactor/compactor/identify.py` - select_probes, majority_vote, classify_retryable, identify_event, load_prompt_text (created)
- `compactor/identify_prompt.txt` - user's test prompt verbatim (created)
- `compactor/compactor/pipeline.py` - cat branch calls identify_event; sentinel removed; name sanitized before composition (modified)
- `compactor/compactor/config.py` - config_path field + resolve_prompt_file (modified)
- `compactor/pyproject.toml` - dependencies = ["ollama>=0.6,<0.7"] (modified)
- `compactor/tests/test_naming.py` - 18 tests: sanitizer fuzz set (created)
- `compactor/tests/test_identify.py` - 34 tests: probe selection, vote, retry surface, prompt resolution, gap purity (created)
- `compactor/tests/test_apply_cli.py` - 4 e2e tests via real subprocess + fake Ollama HTTP server (created)
- `compactor/tests/test_pipeline.py` - TestCatSentinel -> TestCatIdentification (conscious update, pitfall 7) (modified)
- `compactor/tests/test_no_modification.py` - TestApplyMutation docstring/assertions updated for the real identification path (modified)

## Decisions Made
- sanitize_name does NOT hyphenate spaces (deliberate deviation from the C# analog; D-10 fidelity).
- Vote threshold = (probes_sent // 2) + 1; casefold comparison; first-chronological casing recorded (D-10).
- NoName sentinel maps to UnNamed via a module-level casefolded constant set (pitfall 8).
- D-06 retry surface: builtin ConnectionError + httpx.TimeoutException only; ResponseError/ValidationError never retried.
- One chat() call per probe image (three calls for three probes).
- Lazy client construction: importing compactor.identify never requires the ollama package (verified with an import blocker).
- Relative prompt_file resolves against the config file's directory (CompactorConfig.config_path).

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing critical functionality] Conscious update of two Plan 02-01 tests that pinned the sentinel**
- **Found during:** Task 2
- **Issue:** `test_pipeline.py::TestCatSentinel` and `test_no_modification.py::TestApplyMutation` asserted the Plan 02-01 deferral behavior (cat events recorded as errors, files unmutated). Replacing the sentinel changes that contract; pitfall 7 requires a CONSCIOUS update, not silent breakage.
- **Fix:** TestCatSentinel -> TestCatIdentification (two tests: missing-prompt-file error path; D-02 (UnNamed) fallback through the real chain). TestApplyMutation docstring/assertions updated (cat event now errors on the missing prompt file in that subprocess config; the named happy path is proven in test_apply_cli.py against the fake server).
- **Files modified:** compactor/tests/test_pipeline.py, compactor/tests/test_no_modification.py
- **Commit:** 6bb9235

**2. [Rule 2 - Missing critical functionality] Prompt-file resolution tests added beyond the plan's test list**
- **Found during:** Task 3 (plan-level `<verification>`: "a missing or empty prompt file fails loudly naming the path")
- **Issue:** The plan's verification requires the empty-prompt-file failure mode, but no task listed a test for it.
- **Fix:** TestLoadPromptText in test_identify.py (missing, empty, relative-to-config-dir, absolute).
- **Files modified:** compactor/tests/test_identify.py
- **Commit:** 147eb22

**Total deviations:** 2 auto-fixed (both Rule 2). **Impact:** none — both are test-side conscious updates required by the plan's own verification contract.

## Environment Notes (not deviations)
- The harness isolated this executor into a worktree (`agent-a1d040378acab0649`) forked from a stale base that predated the compactor project (#2649 scenario). The worktree branch was fast-forwarded to master (clean `--ff-only`, no history rewrite, no unique work lost) before any task work. Commits land on `worktree-agent-a1d040378acab0649` for the orchestrator to merge back.
- The project venv lives in the main tree (`C:/AnimalDetectorRoot/compactor/.venv`); tests ran with that interpreter from the worktree cwd, so the worktree's `compactor` package is what gets imported (sys.path[0] = cwd).

## Assumptions Resolved This Session
- **A-OLLAMA-REACHABLE: RESOLVED** — the Ollama server at `http://192.168.1.186:11434` is reachable from this host (GET /api/version -> 200, server v0.40.22). The D-02 (UnNamed) fallback was NOT needed for reachability reasons.
- **A-ARRAY-CONTENT: still assumed** — qwencritter25 returning `message.content` as a string is unverified until a real apply run; the wrapper catches pydantic ValidationError per probe and logs it, so the pattern would be visible in the run report.
- **A-NONAME-SENTINEL: implemented** — NoName maps to UnNamed via `NO_NAME_SENTINELS` (a single module-level constant, revisitable).

## Known Stubs
None — every deliverable is wired. The only judgment-dependent item is coverage D8 (a real destructive `--apply` run against the live events dir), which is the user's to run when ready; the fake-server tests prove the client path end-to-end.

## User Setup Required
None — the Ollama server is reachable; the prompt file ships with the user's test prompt. The real roster prompt is a later phase (TEST-01).

## Next Phase Readiness
- Wave 2 (02-02) complete: cat events are named by the local model; the (UnNamed)/(No Name) distinction is pinned by tests.
- Wave 3 (02-03) unblocked: audit/real-data lock plan — it declares the IDENT requirements, which the shared-ID gate holds until its SUMMARY exists.
- The first real `--apply` run against the live events dir will make ~219 LLM calls (73 cat events x 3 probes) per the research projection.

## Self-Check: PASSED

- All 6 created files exist on disk (naming.py, identify.py, identify_prompt.txt, test_naming.py, test_identify.py, test_apply_cli.py).
- All 3 task commits (6bb9235, 9877324, 147eb22) are ancestors of HEAD.
- Full test suite: 170 passed.
- Plan `<verification>`: suite green; sanitize_name pure + strips invalid chars/parens; vote 2-of-3 / unanimous-for-fewer; D-06 retry surface pinned; missing/empty prompt file fails loudly naming the path.

---
*Phase: 02-atomic-event-pipeline*
*Completed: 2026-12-17*
