# Phase 2: Atomic Event Pipeline - Research

**Researched:** 2026-12-17
**Domain:** Destructive batch file transformation (cull + rename) over a live detector output folder, with local-LLM (Ollama) vision naming
**Confidence:** HIGH for codebase/API findings (all verified first-hand this session); MEDIUM for LLM-behavior assumptions (web search disabled in this environment)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **D-01:** Commit ordering — determine the name FIRST, then rename + cull in a single pass through the files. The name is resolved before any filesystem mutation: opossum/other-species → fixed `(No Name)`; cat → LLM identification. Only then are the event's files renamed (marked) and culled. A mid-execution stop leaves an un-culled remainder; the next run applies the logic to that remainder. The user expects eventual convergence. **Reversibility:** costly — this ordering is the architectural guarantee behind "never culled-but-unmarked."
  - **Planner note (C2 surface):** filename-as-state idempotency means the next run skips *marked* files, so the "remainder" it reprocesses is the unmarked subset — the cull curve gets applied to that subset's own (moved) boundaries. This is bounded, not progressive: each file is culled exactly once, then marked forever. Researcher confirmed the convergence argument holds for the real event distribution (see Convergence Analysis below).
- **D-02:** LLM identify failure → ~3 retries, then `UnNamed` fallback (permanent). The user explicitly accepts this trade-off (frees disk space now; the event is frozen as `cat (UnNamed)`).
- **D-03:** Partial rename (file lock) → leave partial, log the error. The user accepts timeline fragmentation in this rare case. No rollback.
- **D-04:** No post-cull invariant check. The compactor does NOT re-run `group_events` on the kept set to verify a single cluster. Trust the curve + the CULL-02 120s gap cap. (User declined the safety net.)
- **D-05:** Default endpoint `http://192.168.1.186:11434` (LAN host, matches newdetector's `system.json`). Config stays overridable.
- **D-06:** Retry trigger = connection/timeout errors only (network-level). A garbage/empty response is NOT retried — it falls straight through to the majority-vote logic (inconsistent → `UnNamed`).
- **D-07:** Client = `ollama` Python package, pinned `>=0.6,<0.7`. Images passed as base64 strings; response parsed handling BOTH `message.content` as string AND as array of `{text}` parts.
- **D-08:** Prompt is user-provided. Phase 2 must read the prompt from a file. Initial test prompt (verbatim): *"Look at the cat in this picture - if it is organge return 'PUMPKIN' only if gray return 'FLUFFY' only.  if there is no cat return 'NoName'"*
- **D-09:** Named events are their own timeline clusters. After rename, `cat (MrWhiskers)` chains ONLY with other `cat (MrWhiskers)` images. **Reversibility:** costly.
- **D-10:** Preserve the LLM's name casing in the filename. Flagged risk: inconsistent casing could split one cat into two clusters; the user accepts this.
- **D-11:** `(UnNamed)` and `(No Name)` stay distinct. `(UnNamed)` = a cat that failed identification (IDENT-03); `(No Name)` = a species never named (IDEM-02).
- **D-12:** Probes are evenly spaced within the event, but exclude the outlier ends (first ~3–4 and last ~3–4 images) when the event is large enough. "If possible" — when the event is too small, use what's available. Exact margin is a planner detail.
- **D-13:** Fewer images than `probe_count` → send all available, scale the vote. The code must not crash.

### Claude's Discretion (planner/researcher to decide)
- Exact outlier margin for probe exclusion (3 vs 4 per end; configurable vs fixed).
- Majority-vote agreement rules (case sensitivity; names not in roster).
- What counts as a "cat" label for IDENT-02 eligibility.
- `--apply` flag design (dry-run default; Phase 2 adds the mutating path).
- Name sanitization (IDENT-05): Windows filename legality.
- Rename mechanism: `Path.replace()` over `Path.rename()`; bounded retry with backoff.

### Deferred Ideas (OUT OF SCOPE)
None — the discussion stayed within the Phase 2 boundary. (Carried-forward v2 items remain tracked in REQUIREMENTS.md: OPS-01..05, SAFE-03.)
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| CULL-01 | Distance-based step-tier keep-rate curve | `select_kept` exists (Phase 1, pure); Phase 2 wires deletion against its pinned contract. Curve projection on live data: 44.6% keep rate [VERIFIED: computed this session] |
| CULL-02 | Hard cap: kept-image gaps never exceed 120s (post-pass) | **Empirically mandatory** — 3/92 live events violate the invariant with the curve alone. Cap post-pass prototype verified: 3 violations → 0, adding back 7 images total [VERIFIED: computed this session] |
| CULL-03 | Data-driven curve (config tiers) | Already shipped in Phase 1 (`compactor.json` cull_curve); Phase 2 consumes it |
| CULL-04 | Culled images hard-deleted | `Path.unlink()`; bounded retry on PermissionError/OSError (C9) |
| CULL-05 | Never delete only-image / boundary images; only EVENT_FILENAME_RE files | Boundary protection is emergent in `select_kept` (distance 0 → keep-all tier); Phase 2 owns the explicit guard |
| IDENT-01 | Identify cats by name via qwencritter25 + user prompt | `ollama` 0.6.5 package API verified end-to-end this session (base64 passthrough confirmed) |
| IDENT-02 | Naming applies to cats only; opossum culled but never named | Eligibility = case-insensitive match on normalized label; opossum → `(No Name)` |
| IDENT-03 | 3 probes per cat event; 2/3 majority wins; inconsistent → `CAT (UnNamed)` | 3 separate LLM calls per event (majority requires 3 independent responses); vote rules = planner discretion (recommendation below) |
| IDENT-04 | Rename to `<datetime> <species> (<name>).jpg`, datetime byte-for-byte | C4: any other prefix format silently breaks `EVENT_FILENAME_RE`; round-trip test required |
| IDENT-05 | Sanitize LLM names for Windows filename legality | Windows rules empirically verified this session (trailing dot/space stripped, invalid chars raise OSError, case-insensitive collision) |
| IDEM-01 | Only act on events whose label has NO parentheses | Marker detection = label contains parentheses; sanitized names never contain parentheses → unambiguous |
| IDEM-02 | Every event gets a parenthetical marker after compacting | Named cats `(name)`; other species `(No Name)`; failed cats `(UnNamed)` |
| IDEM-03 | Parentheses are the single idempotency mechanism; no state store | Filename-as-state; no SQLite, no lock file in v1 |
</phase_requirements>

## Summary

Phase 2 turns the Phase 1 dry-run scanner into a destructive pipeline: for each settled, uncompacted event, resolve the name (LLM for cats, fixed `(No Name)` for other species), then rename (mark) and cull in one pass. The phase's whole point is the atomicity invariant — an event is never left culled-but-unmarked — and the research confirms this invariant is achievable **only with a specific within-pass ordering: rename (mark) BEFORE delete.** That ordering is what makes filename-as-state idempotency (IDEM-03) actually work and what prevents pitfall C2 (progressive over-cull). The delete-first ordering would reintroduce C2 exactly as the original research predicted.

Three findings materially shape the plan. **(1) The CULL-02 120s gap cap is empirically mandatory, not theoretical:** running the shipped curve against the live 6,183-file test folder produces 3 events (3.3%) whose kept-image gaps exceed 120s — caused by slow-cadence (~60s) regions inside otherwise fast-cadence (~6s) events. A verified cap post-pass (fill the source-index span wherever a kept gap exceeds `EVENT_GAP_SECONDS`) fixes all 3 violations while adding back only 7 images total (0.1% of the folder). **(2) The `ollama` 0.6.5 package works with base64-string images (D-07) — verified end-to-end — but raises a pydantic `ValidationError` if the server ever returns `message.content` as an array**, so the "handle both content shapes" requirement cannot be met by attribute access alone; the client wrapper must catch the ValidationError and treat it as a probe failure. **(3) Windows filesystem behavior is empirically confirmed:** `Path.rename()` raises `FileExistsError` onto an existing target while `Path.replace()` atomically overwrites; trailing dots/spaces in filenames are silently stripped; the filesystem is case-insensitive (so `MrWhiskers`/`mrwhiskers` collide as one file — D-10's "split into two clusters" risk manifests at the web-app label layer, not the filesystem layer).

The convergence argument (D-01) holds for the real distribution: each file is deleted at most once, each kept file is marked exactly once, and the unmarked set shrinks monotonically per run. The curve applied to a mid-execution remainder uses the remainder's own boundaries — bounded, not progressive.

**Primary recommendation:** implement the per-event pass as **name → rename-all-kept (mark) → delete-culled**, with the CULL-02 gap cap as a pure post-pass on `select_kept` output, the `ollama` package wrapped in a probe-failure-tolerant caller, and a Python name sanitizer that mirrors ollama-batcher's `SanitizeFileName` plus inner-parenthesis stripping and trailing-dot/space trimming.

## Architectural Responsibility Map

This is a single-process local CLI batch tool — not a multi-tier web app. "Tiers" here are module layers within the compactor package plus external boundaries.

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Event discovery & membership | `scanner.py` (via `grouping.py` seam) | — | Phase 1 already owns this; Phase 2 filters settled + uncompacted from `ScannedEvent` list |
| Keep-set computation (curve) | `cull.py::select_kept` (pure) | — | Phase 1 pinned contract; Phase 2 adds the CULL-02 gap cap as a pure post-pass alongside it |
| Gap cap (CULL-02) | `cull.py` (new pure function) | — | Pure: `timestamps + kept_idx + gap → capped kept_idx`; no I/O; testable in isolation |
| Name resolution (LLM) | new `identify.py` | `config.py` (endpoint/model/timeout) | Ollama client wrapper lives here; probe selection + majority vote + sanitization are pure functions beside it |
| Name sanitization (IDENT-05) | new `naming.py` (or inside `identify.py`) | — | Pure function; fuzz-testable; mirrors ollama-batcher `SanitizeFileName` + Windows rules |
| Filesystem mutation (rename/delete) | new `pipeline.py` (orchestrator) | `scanner.py` (membership) | The atomic per-event pass: name → rename-all → delete-culled; bounded retry on locks |
| Idempotency marker (IDEM-01/02/03) | filename itself (no module) | `pipeline.py` (detection) | Detection = "label contains parentheses"; no state store (IDEM-03) |
| CLI / exit codes / `--apply` | `cli.py` | `report.py` | Phase 1 contract extended: `--apply` store_true; dry-run remains default |
| Run report (SAFE-02) | `report.py` | `cli.py` | Extend EventRow/RunReport for apply mode (renamed/culled/named counts) |
| Grouping semantics | `grouping.py` seam (Phase 1) | MonitorAppweb (external) | Import, never reimplement (GROUP-01); Phase 2 adds no grouping logic |

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| Python | 3.11.15 (venv) | Runtime | Matches MonitorAppweb bytecode; ecosystem floor [VERIFIED: `.venv` python --version this session] |
| `ollama` | 0.6.5 (pin `>=0.6,<0.7`) | Ollama `/api/chat` client | Official client (ollama.com, github.com/ollama/ollama-python); D-07 locked; API verified end-to-end this session |
| pytest | 9.2.0 (installed) | Test framework | Matches MonitorAppweb conventions; established fixtures |

### Supporting (transitive — arrive with `ollama`)

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `httpx` | >=0.27 (0.29.0 resolved) | HTTP transport under `ollama` | Automatic; its exception types (`ConnectError`, `TimeoutException`) define the D-06 retry surface |
| `pydantic` | >=2.9 (2.14 resolved) | Model validation under `ollama` | Automatic; **note:** the project's "no pydantic" rule governs *direct* deps (config stays dataclass+json); the transitive dep via the official client is unavoidable under D-07 [VERIFIED: wheel METADATA this session] |

### Optional (planner decision — see Don't Hand-Roll)

| Library | Version | Purpose | Recommendation |
|---------|---------|---------|----------------|
| Pillow | 13.0.0 (latest on PyPI) | JPEG resize-to-800px + `Image.open().verify()` | **Skip for Phase 2.** Live event images are 640×480 (~80KB median) — below the ecosystem's 800px scale target, so resize is a no-op [VERIFIED: SOF-marker parse of sample images this session]. SOI-marker validation is 2 bytes of pure Python (the web app already does exactly this). Add Pillow only if detector resolution grows past 800px or the planner wants `verify()`-grade validation. |

**Installation:**
```bash
# From C:\AnimalDetectorRoot\compactor, with .venv active:
.venv/Scripts/python.exe -m pip install "ollama>=0.6,<0.7"
# Then declare in pyproject.toml [project] dependencies (Phase 1 left it empty):
#   dependencies = ["ollama>=0.6,<0.7"]
```

**Version verification (this session):**
- `pip index versions ollama` → 0.6.5 latest; 0.6.0–0.6.5 available [VERIFIED: pip index this session]
- `pip index versions pillow` → 13.0.0 latest [VERIFIED: pip index this session]
- `ollama` 0.6.5 wheel METADATA: `Requires-Python: >=3.8`, `Requires-Dist: httpx>=0.27`, `Requires-Dist: pydantic>=2.9`, License MIT, homepage ollama.com, repository github.com/ollama/ollama-python [VERIFIED: wheel inspection this session]

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | Verdict (seam) | Disposition |
|---------|----------|-----|-----------|-------------|---------|-------------|
| `ollama` | PyPI | 0.6.5 published 2026-12-03 (package predates this; 0.0.1→0.6.5 history) | unknown to seam tool | github.com/ollama/ollama-python (per wheel METADATA) | **SUS** (reasons: too-new, unknown-downloads, no-repository) | **Approved with checkpoint** — see analysis below |
| `pillow` | PyPI | 13.0.0 published 2026-10-16 | unknown to seam tool | github.com/python-pillow/Pillow (per seam signals) | **SUS** (reason: unknown-downloads) | Optional — recommend SKIP for Phase 2 (resize is a no-op at 640×480) |

**SUS verdict analysis (both are false positives from heuristic signals, but the protocol checkpoint still applies):**
- The seam tool's "too-new" signal keys on the *latest release date* (2026-12-03 for ollama 0.6.5), not package age. The `ollama` package is the **official Ollama client**: wheel METADATA declares `Summary: The official Python client for Ollama`, homepage `ollama.com` (Ollama's official site), repository `github.com/ollama/ollama-python` (Ollama's official GitHub org), author `hello@ollama.com`, MIT license [VERIFIED: wheel METADATA read this session]. The seam tool's "no-repository" signal contradicts the METADATA's own `Project-URL: repository` field — the tool's data source simply didn't surface it.
- "unknown-downloads" affects both packages equally — the seam tool could not retrieve PyPI download stats in this environment; it is not evidence of suspicion.
- **Per protocol, the planner must still insert a `checkpoint:human-verify` task before installing `ollama`.** The research provides strong legitimacy evidence (official org, official site, MIT, API behavior verified end-to-end this session), but the gate is not waived by researcher analysis.

**Packages removed due to SLOP verdict:** none
**Packages flagged as suspicious [SUS]:** `ollama` (checkpoint required before install), `pillow` (optional; recommend skip)

## Architecture Patterns

### System Architecture Diagram

```
                    ┌─────────────────────────────────────────────────┐
                    │  cli.py  (--apply store_true; dry-run default) │
                    │  exit codes: 0 success / 1 config / 2 unexpected│
                    └──────────────────────┬──────────────────────────┘
                                           │ load_config + validate
                                           ▼
                    ┌─────────────────────────────────────────────────┐
                    │  scanner.py::scan_events(cfg, run_time)        │
                    │  Phase 1: seam → enumerate → group → settling   │
                    │  Phase 2 filter: settled AND label has NO ( )   │
                    └──────────────────────┬──────────────────────────┘
                                           │ List[ScannedEvent] (stable order)
                                           ▼
        ┌──────────────────────────────────────────────────────────────────┐
        │  pipeline.py — per-event atomic pass (error-isolated, SAFE-02)   │
        │                                                                  │
        │  1. RESOLVE NAME (before any mutation — D-01)                      │
        │     • cat (eligibility) → identify.py: 3 probes → 3 LLM calls      │
        │       → majority vote → name | UnNamed                             │
        │     • other species → fixed "(No Name)"  (no LLM call)             │
        │                                                                  │
        │  2. COMPUTE KEEP-SET (pure)                                        │
        │     • cull.select_kept(timestamps, curve)   [Phase 1 contract]      │
        │     • cull.apply_gap_cap(timestamps, kept, EVENT_GAP_SECONDS) [NEW]  │
        │     • CULL-05 explicit guards: only-image, boundary, regex scope     │
        │                                                                  │
        │  3. RENAME ALL KEPT (mark) — Path.replace(), bounded retry           │
        │     <datetime prefix byte-for-byte> <species> (<name>).jpg          │
        │                                                                  │
        │  4. DELETE CULLED — Path.unlink(), bounded retry                    │
        │     (rename-before-delete is the invariant: mark committed first)    │
        └──────────────────────────────────────────────────────────────────┘
                                           │
                    ┌──────────────────────┴──────────────────────┐
                    ▼                                             ▼
        ┌───────────────────────┐                   ┌───────────────────────────┐
        │  filesystem: events/  │                   │  Ollama server (LAN)      │
        │  C:\AnimalDetector... │                   │  192.168.1.186:11434     │
        │  (test folder)        │                   │  model qwencritter25      │
        └───────────────────────┘                   └───────────────────────────┘
                    ▲                                             ▲
                    │ MonitorApp.grouping (editable install)        │ ollama 0.6.5
                    └── grouping.py seam (ONLY MonitorApp import) ──┘
```

**Data flow trace (primary use case):** config → scan (seam) → filter settled+uncompacted → per event: resolve name (LLM or fixed) → compute keep-set (curve + gap cap + guards) → rename all kept (mark) → delete culled → report. The rename-before-delete ordering is the load-bearing invariant.

### Recommended Project Structure

```
compactor/
├── __init__.py          (Phase 1 — unchanged)
├── __main__.py          (Phase 1 — unchanged)
├── grouping.py          (Phase 1 seam — unchanged; ONLY MonitorApp import site)
├── config.py            (Phase 1 + NEW keys: prompt_file, probe_margin, identify_retries)
├── cull.py              (Phase 1 select_kept + NEW apply_gap_cap pure function)
├── scanner.py           (Phase 1 — unchanged; Phase 2 filters its output)
├── identify.py          (NEW: Ollama wrapper, probe selection, majority vote)
├── naming.py            (NEW: sanitize_name pure function — or fold into identify.py)
├── pipeline.py          (NEW: the atomic per-event pass orchestrator)
├── report.py            (Phase 1 + apply-mode fields)
└── cli.py               (Phase 1 + --apply flag, apply path wiring)
tests/
├── test_no_modification.py  (Phase 1 regression lock — MUST be consciously updated)
├── test_cull.py             (Phase 1 — extend with gap-cap tests)
├── test_seam.py / test_parity.py / test_settling.py / test_config*.py / test_cli_errors.py
├── test_gap_cap.py          (NEW: CULL-02 — synthetic slow-cadence region)
├── test_idempotency.py      (NEW: IDEM-01/02/03 — run twice, second is no-op)
├── test_naming.py            (NEW: IDENT-05 sanitizer fuzz set)
├── test_identify.py          (NEW: probe selection, majority vote, retry — mocked Ollama)
├── test_pipeline.py          (NEW: atomic pass ordering, CULL-05 guards, rename format round-trip)
└── test_apply_cli.py         (NEW: --apply end-to-end on tempfile dir)
```

### Pattern 1: Rename-before-delete within the per-event pass (THE invariant)

**What:** For each event: (1) resolve the name with zero filesystem mutation; (2) rename ALL kept files to the marked format; (3) delete the culled files. Marking is committed before any deletion.

**When to use:** Always. This is the ordering that makes IDEM-03 (filename-as-state) work and prevents C2 (progressive over-cull).

**Why this order and not delete-first:** With delete-first, a mid-execution stop leaves kept files unmarked while culled files are already gone; the next run re-applies the curve to the already-culled subset and culls harder — C2's progressive over-cull, exactly as `.planning/research/PITFALLS.md` C2 predicts. With rename-first, a stop leaves marked files (never reprocessed — IDEM-01 skips them) plus an unmarked remainder that the next run processes; the unmarked set shrinks monotonically and converges. The discussion log's recommended option was "Rename first, then cull"; the user's D-01 free-text ("determine name first ... then apply rename and cull in a single pass") is consistent with it. **The planner must make this ordering explicit in the plan — it is not implied by the requirements text.**

**Convergence analysis (D-01 planner note — CONFIRMED against real data):**
- Each file is deleted at most once (once gone, gone). Each kept file is marked exactly once (marked files are skipped forever — IDEM-01).
- A mid-execution stop leaves an unmarked remainder; the next run applies the curve to the remainder's OWN boundaries (the remainder's first/last images are distance-0 → keep-all tier → always kept). Bounded, not progressive.
- Real distribution [VERIFIED: computed this session from `C:\AnimalDetectorRoot\events`]: 92 clusters (73 cat, 19 opossum), sizes min=2 / median=46 / max=265, 0 single-image. Curve projection: 2,760 kept / 3,423 culled (44.6% keep). The argument holds at every size in this distribution.
- Rename order WITHIN an event: chronological (matches the curve's time-sorted semantics; makes the remainder contiguous if interrupted).

### Pattern 2: CULL-02 gap cap as a pure post-pass

**What:** After `select_kept` returns kept indices, scan consecutive kept timestamps; wherever a kept gap exceeds `EVENT_GAP_SECONDS` (imported via the seam — never a literal), fill the entire source-index span between the two kept indices. Filling the full span guarantees every consecutive kept gap is a source gap (≤ gap, since `group_events` chained them into one cluster).

**When to use:** Always, on every event, before deletion. This is CULL-02's "effective keep-rate = max(curve, cap)."

**Empirical necessity [VERIFIED: computed this session]:** The shipped curve alone produces **3 kept-gap violations >120s across 92 live events** (events 20261211_233835, 20261214_060410, 20261216_002121). Mechanism: slow-cadence (~60s) regions inside otherwise fast-cadence (~6s) events — the curve's "every 4th" stride leaves 123–141s gaps there. This is pitfall C5 realized in the live data, NOT a hypothetical. The cap post-pass prototype fixed all 3 violations, adding back only 7 images total (0.1% of 6,183 files).

**Reference implementation (verified this session):**
```python
def apply_gap_cap(timestamps, kept_idx, gap):
    """CULL-02 post-pass. `gap` = EVENT_GAP_SECONDS imported via the seam.
    Fills the source-index span wherever a consecutive KEPT gap exceeds gap.
    Filling the full span is the minimal construction that guarantees the
    invariant: every consecutive kept gap then equals a source gap (<= gap,
    because group_events chained the event into one cluster)."""
    kept = sorted(set(kept_idx))
    if len(kept) < 2:
        return kept
    result = list(kept)
    changed = True
    while changed:
        changed = False
        new = [result[0]]
        for k in range(1, len(result)):
            i, j = result[k - 1], result[k]
            gap_s = (timestamps[j] - timestamps[i]).total_seconds()
            if gap_s > gap and j > i + 1:
                new.extend(range(i + 1, j))  # fill the culled span
                changed = True
            new.append(j)
        result = sorted(set(new))
    return result
```
Note: `gap` must be the imported `EVENT_GAP_SECONDS` (GROUP-02) — the seam source declares it verbatim at `MonitorAppweb/MonitorApp/grouping.py:32`: `EVENT_GAP_SECONDS = 120` [VERIFIED: read this session]. The test `test_seam.py::test_no_literal_gap_in_compactor` asserts no literal "120" in scanner.py/cull.py/grouping.py [VERIFIED: tests/test_seam.py:125-132]; extend that assertion to any new module holding gap math.

### Pattern 3: Ollama client wrapper (D-06/D-07 exception surface)

**What:** A thin wrapper around `ollama.Client` that (a) constructs with config-driven host + timeout, (b) classifies exceptions into retryable (connection/timeout) vs non-retryable (everything else), (c) extracts the response text handling both content shapes.

**Verified exception surface [VERIFIED: wheel source inspection this session]:**
- `httpx.ConnectError` → package wraps into Python `ConnectionError` (message: "Failed to connect to Ollama...") — **retryable per D-06**.
- `httpx.TimeoutException` (ConnectTimeout/ReadTimeout/...) → **propagates uncaught** — **retryable per D-06**.
- `httpx.HTTPStatusError` → package wraps into `ResponseError` (e.g., 404 model-not-found, 500) — NOT a connection/timeout error; per D-06 literal reading, not retried → probe failure. (Planner may choose to also retry 5xx; D-06 says connection/timeout only.)
- pydantic `ValidationError` → **propagates uncaught** when the server returns `message.content` as an array (see Pitfall: array content). Treat as probe failure (not retried — D-06).

**Verified call shape [VERIFIED: end-to-end this session]:**
```python
import ollama
client = ollama.Client(host=cfg.ollama_endpoint, timeout=cfg.ollama_timeout_seconds)
response = client.chat(
    model=cfg.ollama_model,
    messages=[{"role": "user", "content": prompt_text, "images": [b64_1, b64_2, b64_3]}],
    stream=False,
    think=False,
    keep_alive=cfg.ollama_keep_alive,          # "5m" default
    options={"num_ctx": cfg.ollama_num_ctx},  # only if configured
)
text = response.message.content  # Optional[str]
```
- Raw base64 strings in `images` pass through **verbatim** (the package's `_copy_images` wraps each value into `Image(value=...)`; the serializer's `b64decode` check accepts valid base64 and forwards it). Verified: payload `messages[0].images` contained the exact base64 strings. [VERIFIED this session]
- `timeout` is forwarded to `httpx.Client` (float seconds). `keep_alive` and `think` are real `chat()` parameters. `Options.num_ctx` exists. [VERIFIED this session]
- **One call per probe image** — 3 separate `client.chat()` calls per cat event. A single call with 3 images yields ONE response; IDENT-03's 2/3 majority requires 3 independent responses. Call volume: 73 cat events × 3 = **219 LLM calls per first apply run** against the live test folder; subsequent runs make 0 calls (all events marked).

### Pattern 4: Name sanitization (IDENT-05)

**What:** A pure `sanitize_name(raw) -> str` that mirrors ollama-batcher's `SanitizeFileName` (strip invalid chars, collapse whitespace) PLUS the IDENT-05-specific rules: strip inner parentheses, trim trailing dots/spaces.

**Windows rules — empirically verified this session [VERIFIED: filesystem probe this session]:**
- Invalid chars `< > : " / \ | * ?` and control chars 0x00–0x1F → writing a file with `<` raises `OSError`. Strip them.
- Trailing dots/spaces are **silently stripped by Windows** (`"trail. "` → `"trail"` on disk). A name ending in `.` or ` ` produces a different filename than the LLM returned — trim before composing.
- Filesystem is **case-insensitive**: `casetest.txt` write overwrote `CaseTest.txt` (one file, content replaced). D-10's casing risk therefore manifests at the web-app *label* layer (strict label equality splits clusters), not the filesystem layer.
- Reserved names (CON, PRN, AUX, NUL, COM1-9, LPT1-9) only matter if the ENTIRE filename is reserved — `cat (CON).jpg` is fine; no special handling needed beyond noting it.
- The ecosystem's `SanitizeFileName` (ollama-batcher/Program.cs:403-416) strips invalid chars, collapses whitespace, and replaces spaces with hyphens. It does NOT strip inner parentheses or trailing dots — IDENT-05 requires those. Mirror the pattern, extend the rules.

**Planner decision (recommendation):** vote case-insensitively (casefold + trim + collapse whitespace for comparison); record the winning name in the casing of the first response (chronological probe order) that matches the winner — preserves D-10 (LLM casing) while making the vote robust to casing drift. Strip/replace inner parentheses in the name (IDENT-05 explicitly lists them; also keeps IDEM-01 marker detection unambiguous).

### Pattern 5: Idempotency marker detection (IDEM-01)

**What:** An event is "uncompacted" iff its label (the `(.+?)` group captured by `EVENT_FILENAME_RE`) contains NO parentheses. Marked events are skipped entirely.

**Why unambiguous:** sanitized names never contain parentheses (IDENT-05 strips them), so a label with parentheses is always a compactor-written marker, never a detector-written label. The detector writes plain labels (`cat`, `opossum`, `opossum_consensus` → normalized). Detection: `"(" in ev.animal` (or a regex `\(.*\)` — equivalent given the sanitizer guarantee).

**Interaction with grouping:** renamed events form their own clusters (strict label equality — D-09). A partially-renamed event (D-03) splits into a marked cluster (skipped) + an unmarked cluster (processed next run). Each cluster is processed independently; convergence holds.

### Anti-Patterns to Avoid

- **Delete-before-rename:** reintroduces C2 progressive over-cull. Never do this.
- **Hardcoding 120:** the gap must be the imported `EVENT_GAP_SECONDS` (GROUP-02); `test_seam.py` enforces no literal "120" in scanner/cull/grouping — extend to new modules.
- **Reimplementing grouping/normalization:** import via the seam only (GROUP-01/03).
- **One LLM call with 3 images:** yields one response — no majority vote possible. 3 calls per event.
- **Trusting `response.message.content` to handle array content:** the package raises ValidationError before your code sees it (Pitfall below).
- **`Path.rename()` for the marked target:** raises `FileExistsError` if the target exists [VERIFIED this session]; use `Path.replace()`.
- **Letting a per-event failure abort the run:** SAFE-02 error isolation — catch per event, record in report, continue.
- **Touching in-progress events:** the settling filter (SAFE-04) already flags them; Phase 2 processes settled + uncompacted only.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Event grouping / membership | Any reimplementation | `MonitorApp.grouping` via the seam (Phase 1) | Core value; drift risk (C3) |
| Keep-set curve | New curve math | `cull.select_kept` (Phase 1, pure, contract-pinned) | Already tested; Phase 2 deletes against it |
| Ollama HTTP transport | Raw `requests`/`httpx` POST | `ollama` 0.6.5 package (D-07) | Official client; base64 passthrough verified; avoids two HTTP stacks |
| JPEG resize to 800px | Pillow pipeline (for now) | Nothing — images are 640×480, below the 800px target | Resize is a no-op [VERIFIED this session]; revisit if detector resolution grows |
| JPEG validation | Pillow `Image.open().verify()` | SOI-marker check (`data[0]==0xFF and data[1]==0xD8`, min 68 bytes) — the web app's own pattern | 2 bytes of pure Python; matches MonitorAppweb `app.py:69` |
| File-lock retry | Custom backoff framework | Bounded retry loop mirroring `app.py::_read_image_with_retry` (count + delay) | Established ecosystem pattern (C9) |
| Idempotency state | SQLite/manifest store | Filename-as-state (IDEM-03) | Locked decision; no state store in v1 |
| Name sanitization | Ad-hoc regex | Mirror ollama-batcher `SanitizeFileName` + IDENT-05 extensions | Proven pattern in-ecosystem |

**Key insight:** Phase 1 deliberately shipped the pure, tested primitives (`select_kept`, `scan_events`, the seam). Phase 2's job is orchestration + the two new pure functions (gap cap, sanitizer) + the Ollama wrapper — not re-deriving anything Phase 1 pinned.

## Common Pitfalls

### Pitfall 1: C5 — the curve alone fragments events (EMPIRICALLY CONFIRMED)
**What goes wrong:** 3/92 live events (3.3%) get kept-gap violations >120s from the curve alone [VERIFIED: computed this session]. The web app then splits them into multiple timeline clusters after culling.
**Why it happens:** slow-cadence (~60s) regions inside fast-cadence (~6s) events; the curve's stride leaves gaps up to 240s at 60s cadence.
**How to avoid:** the CULL-02 gap cap post-pass (Pattern 2) — verified to fix all 3 violations.
**Warning signs:** post-cull `group_events` returns >1 cluster for one original event; kept gaps >120s.

### Pitfall 2: C2 — progressive over-cull if the ordering is wrong
**What goes wrong:** delete-before-rename (or any ordering where deletion precedes marking) leaves kept files unmarked after a mid-execution stop; the next run re-culls the already-culled subset, harder each time.
**Why it happens:** the curve is derived from current folder state; unmarked = reprocessable.
**How to avoid:** rename-before-delete (Pattern 1). Marked files are skipped forever (IDEM-01).
**Warning signs:** file count for a date/animal shrinks across runs beyond the curve's projection.

### Pitfall 3: C4 — rename format silently breaks the web app regex
**What goes wrong:** if `<datetime>` is not exactly `YYYYMMDD_HH_MM_SS`, `EVENT_FILENAME_RE` fails to match and the image vanishes from the web app with no error.
**Why it happens:** the regex is `^(\d{8})_(\d{2})_(\d{2})_(\d{2})\s(.+?)\.jpg$` [VERIFIED: MonitorAppweb/MonitorApp/grouping.py:36, quoted verbatim: `EVENT_FILENAME_RE = re.compile(r"^(\d{8})_(\d{2})_(\d{2})_(\d{2})\s(.+?)\.jpg$")`].
**How to avoid:** preserve the original filename's datetime prefix byte-for-byte (the prefix IS the original `YYYYMMDD_HH_MM_SS`); only the species portion changes. Round-trip test: rename → `EVENT_FILENAME_RE.match(new_name)` succeeds → captured animal group == `<species> (<name>)`.
**Warning signs:** renamed events missing from the web app timeline.

### Pitfall 4: array content raises ValidationError inside the package
**What goes wrong:** D-07 requires handling `message.content` as both string and array-of-`{text}`. With the `ollama` package, array content raises a pydantic `ValidationError` inside `client.chat()` — before compactor code can inspect it [VERIFIED: empirical test this session — `ChatResponse.model_validate` with array content fails].
**Why it happens:** `Client._request` does `cls(**response.json())`; `Message.content` is typed `Optional[str]`.
**How to avoid:** the identify wrapper catches `ValidationError` per probe and treats it as a probe failure (not retried — D-06). If ALL probes fail this way, every cat event becomes `(UnNamed)` — a silent mis-identification at scale. Whether qwencritter25 actually returns array content is UNVERIFIED (web search disabled) [ASSUMED]; the C# `OllamaClient.cs:105-194` handles it defensively, suggesting the user has seen shape drift. If array content proves real in practice, the raw-HTTP fallback (requests) is the escape hatch — but D-07 locked the package, so flag for the user rather than switching silently.
**Warning signs:** every cat event lands as `(UnNamed)` with ValidationError in logs.

### Pitfall 5: C9 — file locks during delete/rename
**What goes wrong:** `PermissionError`/`OSError` when the detector writes or the web app serves a file being renamed/deleted.
**How to avoid:** bounded retry with backoff on every delete/rename (mirror `app.py::_read_image_with_retry`); the settling filter (SAFE-04) already avoids in-progress events. D-03: a file locked mid-rename → leave partial, log, no rollback.
**Warning signs:** PermissionError in logs; events split into marked + unmarked clusters.

### Pitfall 6: M5 — cat-eligibility fragility
**What goes wrong:** a strict `label == "cat"` check misses `Cat`/`CAT` or future `cat_consensus` variants.
**How to avoid:** eligibility = case-insensitive exact match on the NORMALIZED label (`ev.animal` from the scanner is already normalized via the enumeration choke point). Recommend: `ev.animal.lower() == "cat"`. Unknown labels (dog, ferret — the detector whitelist includes them) are culled-but-never-named → `(No Name)`.
**Warning signs:** cat events silently skipped; opossum events getting LLM calls.

### Pitfall 7: test_no_modification.py is a deliberate regression lock
**What goes wrong:** Phase 2 adds the write path (`--apply`); the Phase 1 test asserts the CLI leaves the dir byte-identical. Its docstring says: "This test is the PERMANENT regression lock for Phase 2 (which WILL add deletion behind --apply): any future phase that adds a write path must consciously update this test — it must not start failing silently." [VERIFIED: tests/test_no_modification.py:8-10, quoted verbatim]
**How to avoid:** the plan must consciously update this test: dry-run (no `--apply`) must STILL leave the dir byte-identical; `--apply` mutates as expected. Do not delete the test — split it (dry-run lock preserved, apply-path assertions added).

### Pitfall 8: NoName vs UnNamed interaction (planner decision)
**What goes wrong:** the test prompt returns `NoName` ("no cat"); the failure fallback is `UnNamed`; other species get `(No Name)`. Three similar strings invite confusion.
**Recommendation:** treat the test prompt's `NoName` as a sentinel meaning "no cat identified" → map to `UnNamed` (D-11 defines `(UnNamed)` = "a cat that failed identification"; "LLM says no cat" for a cat-labeled event is an identification failure). This avoids a third marker string and keeps D-11's two-way distinction clean. The real roster prompt (later) will return real names; `NoName` won't appear. **Planner confirms.**
**Alternative:** treat `NoName` as a literal name vote → `cat (NoName).jpg`. Rejected: creates a third marker string confusable with `(No Name)`.

### Pitfall 9: majority-vote rules (planner decision)
**Recommendation:** vote case-insensitively (casefold + trim + collapse whitespace); a vote is "valid" if non-empty after sanitization; winner needs ≥ ceil(P/2)+... — for P=3, ≥2 votes (2/3 per IDENT-03); for P<3 (D-13 graceful degradation), require unanimous agreement (2/2, 1/1). No 2/3 agreement → `UnNamed`. No roster validation in Phase 2 (roster is OPS-04, v2) — accept any sanitized non-empty name the LLM returns.
**Planner confirms** the exact threshold formula for variable P (D-13 scales the vote).

## Code Examples

### CULL-05 explicit guards (Phase 2 owns these per cull.py docstring)

The `select_kept` contract is pinned verbatim in `compactor/compactor/cull.py:43-47` [VERIFIED: read this session]:
```
      - Boundary images (first and last of the event) have distance 0 =>
        first (keep-all) tier => always kept (CULL-05 boundary protection
        is emergent; Phase 2 owns the explicit guard).
      - Single-image event: first == last, distance 0, kept -> [0].
      - Empty event -> [].
```

```python
# Boundary protection is EMERGENT in select_kept (first/last have distance 0
# -> keep-all tier), but CULL-05 requires an EXPLICIT guard:
def guarded_kept(timestamps, kept_idx):
    """CULL-05: never delete an event's only image; never delete boundaries."""
    if not timestamps:
        return []
    if len(timestamps) == 1:
        return [0]                      # only image -> keep
    kept = set(kept_idx)
    kept.add(0)                         # first (boundary)
    kept.add(len(timestamps) - 1)        # last (boundary)
    return sorted(kept)
```

### Rename format composition (IDENT-04 / C4)
```python
# <datetime> prefix = the ORIGINAL filename's YYYYMMDD_HH_MM_SS, byte-for-byte.
# Only the species portion changes: <species> (<name>)
# species = ev.animal (the NORMALIZED label from the scanner — C6: normalize
# before composing; opossum_consensus -> opossum).
def marked_name(original_stem: str, species: str, name: str) -> str:
    # original_stem e.g. "20261211_23_38_35 cat" -> prefix "20261211_23_38_35"
    prefix = original_stem.split(" ", 1)[0]          # YYYYMMDD_HH_MM_SS
    return f"{prefix} {species} ({name}).jpg"
# Round-trip test: EVENT_FILENAME_RE.match(marked_name(...)) must succeed and
# the captured animal group must equal f"{species} ({name})".
```

### Bounded retry for filesystem mutation (C9 / D-03)
```python
def with_retry(fn, attempts=3, delay_s=0.25):
    """Mirror app.py::_read_image_with_retry: bounded retry on locks."""
    last = None
    for i in range(attempts):
        try:
            return fn()
        except (PermissionError, OSError) as exc:
            last = exc
            time.sleep(delay_s * (i + 1))   # simple backoff
    raise last   # caller (pipeline) records the error per-event (SAFE-02)
```

### Probe selection (D-12/D-13)
```python
def select_probes(n: int, probe_count: int, margin: int) -> list[int]:
    """Evenly spaced indices, excluding outlier ends when possible.
    n <= probe_count -> all indices (D-13 graceful degradation).
    n - 2*margin >= probe_count -> evenly spaced over [margin, n-margin).
    otherwise -> evenly spaced over [0, n) (margin is 'if possible')."""
    if n <= probe_count:
        return list(range(n))
    lo, hi = (margin, n - margin) if n - 2 * margin >= probe_count else (0, n)
    span = hi - lo
    # deterministic: P evenly spaced positions across the span
    return [lo + round(k * (span - 1) / (probe_count - 1)) for k in range(probe_count)] \
        if probe_count > 1 else [lo]
```
Planner detail: exact even-spacing formula (round vs floor vs midpoint-of-third); margin default 3, configurable (`probe_margin` config key) per D-12's "3 or 4 ... configurable?" discretion.

## State of the Art

| Old Approach (research SUMMARY.md, superseded) | Current Approach (Phase 2 decisions) | When Changed | Impact |
|--------------|------------------|--------------|--------|
| SQLite state store for cull idempotency | Filename-as-state (IDEM-03); parentheses marker | Roadmap revision 2026-12-17 | No state store; marker written atomically with cull (rename-before-delete) |
| Lock file for overlapping runs (SAFE-03) | Dropped from v1; Task Scheduler manages overlap | Roadmap revision 2026-12-17 | Moved to v2 |
| Post-cull invariant check (re-run group_events, rollback) | Declined by user (D-04); trust curve + CULL-02 cap | Phase 2 discussion | Cap post-pass must be correct by construction; TESTS verify the invariant (success criterion 4), runtime does not |
| 6-phase roadmap (cull executor / rename / identify separate) | 3-phase roadmap; Phase 2 = unified atomic pipeline | Roadmap revision | identify→name→cull→rename is ONE pass per event |

**Deprecated/outdated:**
- `.planning/research/SUMMARY.md` 6-phase plan and SQLite/lock-file recommendations — superseded by the 3-phase roadmap and filename-as-state. Use PITFALLS.md for awareness only.

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | qwencritter25 returns `message.content` as a string (not array) for `/api/chat` | Pitfall 4 | If array: every cat event → `(UnNamed)` via ValidationError catch. Mitigation: catch + log; raw-HTTP fallback exists but D-07 locked the package — flag to user. |
| A2 | Windows filename rules (invalid chars, trailing dot/space strip, case-insensitivity) | Pattern 4 | Empirically verified THIS session on the target machine (Windows 11) — low risk. |
| A3 | The detector writes lowercase `cat` labels consistently | Pitfall 6 | Live data shows 5,244 lowercase `cat`; case-insensitive eligibility check makes this moot. |
| A4 | Ollama server at 192.168.1.186:11434 is reachable from the compactor host | Environment | If unreachable: D-02 retries → `(UnNamed)` fallback; events still compact (disk freed), just unnamed. |
| A5 | `NoName` sentinel → `UnNamed` mapping is the desired interaction | Pitfall 8 | Planner confirms; alternative (literal `(NoName)` marker) rejected for D-11 cleanliness. |
| A6 | Majority-vote threshold formula for variable P (D-13) | Pitfall 9 | Planner confirms; recommendation: ≥2 of 3 for P=3, unanimous for P<3. |
| A7 | Pillow is unnecessary for Phase 2 (images 640×480 < 800px target) | Standard Stack | If detector resolution grows past 800px, payload grows; add Pillow then. SOI validation is pure Python regardless. |

## Open Questions

1. **Exact probe margin (3 vs 4) and even-spacing formula** — D-12 leaves it to the planner. Recommendation: configurable `probe_margin` (default 3); even-spacing via the formula in Code Examples. Planner confirms. **(RESOLVED in 02-02 Task 2: `probe_margin` config key, default 3, validated >= 0; even-spacing formula per Code Examples.)**
2. **Whether to retry on `ResponseError` (HTTP 4xx/5xx)** — D-06 says connection/timeout only. A 404 (model not found) would fail all probes → `(UnNamed)` for every cat event. Recommendation: follow D-06 literally (no retry on ResponseError), but LOG it prominently so the user sees "model not found" rather than silent UnNamed mass. Planner confirms. **(RESOLVED in 02-02 Task 2: `classify_retryable` returns False for `ResponseError` per D-06; probe failures are logged per-probe so the pattern is visible in the run report.)**
3. **Prompt file location/config key** — D-08 requires the prompt to exist for any LLM call. Recommendation: new config key `prompt_file` (path, default `identify_prompt.txt` next to the config); Phase 2 ships the user's test prompt as the initial file. Planner confirms. **(RESOLVED in 02-01 Task 1 + 02-02 Task 2: `prompt_file` config key, default `identify_prompt.txt`, resolved relative to the config file's directory; missing/empty file fails loudly naming the path.)**
4. **Report shape for apply mode** — SAFE-02 structure exists; Phase 2 adds renamed/culled/named counts per event. Planner designs the EventRow extension. **(RESOLVED in 02-01 Task 1: `EventRow` gains `renamed`, `culled`, `name` fields with defaults; the Totals line carries apply-mode counts.)**
5. **`--apply` + `--events-dir` interaction** — confirm the CLI override still wins over config in apply mode (Phase 1 pattern). **(RESOLVED in 02-02 Task 3: `test_apply_cli.py` asserts the `--events-dir` override still wins over the config file in apply mode.)**

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python | runtime | ✓ | 3.11.15 (.venv) | — |
| MonitorApp (editable install) | grouping seam | ✓ | 0.1.0 @ C:\AnimalDetectorRoot\MonitorAppweb | — |
| pytest | tests | ✓ | 9.2.0 | — |
| `ollama` package | IDENT-01 | ✗ (not yet installed) | 0.6.5 on PyPI | raw HTTP via requests (D-07 fallback per CLAUDE.md) — but D-07 locked the package; install it |
| Ollama server (192.168.1.186:11434) | IDENT-01 | ? (LAN host, unverified from this machine) | — | D-02: ~3 retries → `(UnNamed)` fallback; events still compact |
| Events test folder | all | ✓ | C:\AnimalDetectorRoot\events (6,183 files) | E:\events refresh source |
| Pillow | optional resize | ✗ | 13.0.0 on PyPI | not needed (640×480 images) |

**Missing dependencies with no fallback:** none blocking — `ollama` is installable (PyPI verified); the Ollama server reachability is the only unknown, and D-02's UnNamed fallback degrades gracefully.

## Security Domain

`security_enforcement: true`, ASVS level 1 (`.planning/config.json`).

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no | Local CLI, no auth surface |
| V3 Session Management | no | No sessions |
| V4 Access Control | limited | Filesystem scope discipline: only EVENT_FILENAME_RE-matching files in the configured events_dir are touched; non-event files (Arm logs, temp.jpg) never deleted |
| V5 Input Validation | yes | LLM-returned names are untrusted input → sanitize (IDENT-05) before they become filename components; config validation already fail-fast (Phase 1) |
| V6 Cryptography | no | No crypto surface |

### Known Threat Patterns

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| LLM-returned name contains path separators / invalid chars → filesystem escape or crash | Tampering | sanitize_name strips `< > : " / \ | * ?` + control chars + inner parens; name is a filename COMPONENT, never a path |
| LLM-returned name is extremely long → MAX_PATH overflow | Denial of service | length cap on sanitized name (planner detail; rename format is short per CLAUDE.md) |
| Ollama endpoint spoofing / MITM on LAN | Spoofing | out of scope for v1 (LAN-only, no TLS); config-driven endpoint is the control |
| Accidental deletion of non-event files | Tampering | only files matching EVENT_FILENAME_RE are candidates (scanner enumeration choke point); CULL-05 guards |

## Sources

### Primary (HIGH confidence — verified first-hand this session)
- `ollama` 0.6.5 wheel (PyPI) — METADATA, `_client.py`, `_types.py` source inspection + empirical API tests (base64 passthrough, ValidationError on array content, exception surface, Options.num_ctx, Client construction)
- `C:\AnimalDetectorRoot\events` live data — 6,183 files scanned via the seam; 92 clusters; curve projection; 3 gap violations; cap post-pass prototype
- `C:\AnimalDetectorRoot\compactor\compactor\*.py` — all Phase 1 modules read (cull, scanner, grouping, config, cli, report)
- `C:\AnimalDetectorRoot\MonitorAppweb\MonitorApp\grouping.py` + `config.py` + `app.py` — seam source read
- `C:\AnimalDetectorRoot\compactor\tests\*.py` — test conventions read (test_seam, test_no_modification, test_cull, test_parity)
- `C:\AnimalDetectorRoot\newdetector\Modules\Detection\OllamaClient.cs` + `system.json` + `animals.json` — payload/prompt/endpoint reference
- `C:\AnimalDetectorRoot\quickvalidator\ollama-batcher\Program.cs` — SanitizeFileName pattern
- Windows filesystem probe — rename/replace/trailing-dot/case-insensitivity behavior
- `gsd-tools query package-legitimacy check` — ollama/pillow verdicts

### Secondary (MEDIUM confidence)
- `.planning/research/PITFALLS.md` + `SUMMARY.md` — prior research (C1-C9, M1-M7); used for awareness, partially superseded

### Tertiary (LOW confidence — flagged)
- A1 (array content behavior of qwencritter25) — web search disabled; unverified
- A4 (Ollama server reachability) — not probed from this machine

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — ollama 0.6.5 API verified end-to-end this session; versions confirmed via pip index
- Architecture: HIGH — patterns grounded in read source + empirical probes; rename-before-delete ordering derived from C2 analysis and confirmed against the discussion log
- Pitfalls: HIGH for codebase-grounded (C2/C4/C5/C9 empirically confirmed); MEDIUM for LLM-behavior assumptions (A1)

**Research date:** 2026-12-17
**Valid until:** ~2027-01-16 (30 days — stable local ecosystem; revisit if MonitorAppweb grouping changes or ollama releases 0.7+)