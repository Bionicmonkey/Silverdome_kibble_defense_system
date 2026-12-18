# Phase 02: Atomic Event Pipeline - Pattern Map

**Mapped:** 2026-12-17
**Files analyzed:** 19 (10 new, 9 modified)
**Analogs found:** 18 / 19 (17 exact-or-role-match, 1 no analog)

All analog paths below were verified git-TRACKED in their respective repos
(`git ls-files` from each repo root). No mirror/install paths are named.

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `compactor/identify.py` (NEW) | service (external API client) | request-response (batch: 3 LLM calls per cat event) | `newdetector/Modules/Detection/OllamaClient.cs` (payload + exception→null) + `compactor/scanner.py` (module conventions) | role-match (cross-language) |
| `compactor/naming.py` (NEW) | utility (pure transform) | transform | `quickvalidator/ollama-batcher/Program.cs:403-416` (`SanitizeFileName`) + `compactor/cull.py` (pure-module style) | role-match (cross-language) |
| `compactor/pipeline.py` (NEW) | service (orchestrator) | file-I/O batch (rename + delete, per-event isolation) | `compactor/cli.py:123-154` (per-event loop) + `MonitorAppweb/MonitorApp/app.py:41-91` (bounded retry) | role-match |
| `identify_prompt.txt` (NEW) | config/data | — | none in-repo (ecosystem embeds prompts in JSON: `newdetector` `animals.json:prompttemplate`) | NO ANALOG |
| `compactor/cull.py` (MOD) | utility (pure) | transform | itself — `select_kept` (lines 29-75) | exact |
| `compactor/config.py` (MOD) | config | transform/validation | itself — `validate_config`/`_require_int`/`load_config` | exact |
| `compactor/cli.py` (MOD) | controller | request-response | itself — `main()` exit-code handling | exact |
| `compactor/report.py` (MOD) | utility (formatting) | transform | itself — `EventRow`/`RunReport`/`format_run_report` | exact |
| `compactor.json` (MOD) | config | — | itself | exact |
| `pyproject.toml` (MOD) | config | — | itself (add `ollama>=0.6,<0.7` to `dependencies`) | exact |
| `tests/test_gap_cap.py` (NEW) | test | — | `tests/test_cull.py` | exact |
| `tests/test_naming.py` (NEW) | test | — | `tests/test_cull.py` (pure-function contract tests) | exact |
| `tests/test_identify.py` (NEW) | test | — | `tests/test_settling.py` (monkeypatch conventions); no existing mocked-HTTP test | role-match |
| `tests/test_idempotency.py` (NEW) | test | — | `tests/test_settling.py` + `tests/test_no_modification.py` (tempfile burst fixtures) | exact |
| `tests/test_pipeline.py` (NEW) | test | — | `tests/test_settling.py` + `tests/test_no_modification.py` | exact |
| `tests/test_apply_cli.py` (NEW) | test | — | `tests/test_cli_errors.py` (`_run_cli` subprocess helper) + `tests/test_no_modification.py` (`burst_setup`) | exact |
| `tests/test_no_modification.py` (MOD) | test | — | itself — MUST be consciously split (Pitfall 7) | exact |
| `tests/test_seam.py` (MOD) | test | — | itself — extend `TestGapConstantPurity` file list | exact |
| `tests/test_cull.py` (MOD, optional) | test | — | itself — extend with gap-cap tests OR keep gap-cap tests in `test_gap_cap.py` | exact |

**NOT modified (Phase 1 frozen):** `compactor/scanner.py`, `compactor/grouping.py`,
`compactor/__init__.py`, `compactor/__main__.py`. Phase 2 filters `scan_events`
output; it does not change it. The seam stays the ONLY MonitorApp import site
(enforced by `tests/test_seam.py:150-158`).

---

## Pattern Assignments

### `compactor/identify.py` (service, request-response batch)

**Primary analog:** `C:/AnimalDetectorRoot/newdetector/Modules/Detection/OllamaClient.cs` (tracked)
**Secondary analog:** `C:/AnimalDetectorRoot/compactor/compactor/scanner.py` (module/docstring conventions)
**Verified call shape:** 02-RESEARCH.md "Pattern 3" (end-to-end verified this session)

**Payload pattern** (`OllamaClient.cs:41-54`) — the exact message shape the
`ollama` package must receive (D-07: images as base64 strings):
```csharp
var payload = new
{
    model = config.Model,
    messages = (object[])new object[]
    {
        new { role = "user", content = promptTemplate, images = new[] { imageBase64 } },
    },
    stream = false,
};
```
Python equivalent (RESEARCH Pattern 3, verified): `client.chat(model=..., messages=[{"role": "user", "content": prompt_text, "images": [b64_1, b64_2, b64_3]}], stream=False, think=False, keep_alive=..., options={"num_ctx": ...})`.
**One call per probe image** — 3 separate `client.chat()` calls per cat event
(IDENT-03 majority requires 3 independent responses; one call with 3 images
yields ONE response).

**Exception→fallback pattern** (`OllamaClient.cs:82-97`) — the ecosystem
contract is "return null on any failure"; Phase 2 refines it per D-06:
```csharp
catch (OperationCanceledException) { return null; }        // timeout
catch (HttpRequestException) { return null; }              // network
catch (Exception ex) when (...) { return null; }           // catch-all
```
Phase 2 exception classification (RESEARCH Pattern 3, wheel-source verified):
| Exception | Retry per D-06? | Disposition |
|-----------|-----------------|-------------|
| Python `ConnectionError` (package wraps `httpx.ConnectError`) | YES (~3 retries, D-02) | network-level |
| `httpx.TimeoutException` (propagates uncaught) | YES | network-level |
| `ResponseError` (package wraps `httpx.HTTPStatusError`, e.g. 404) | NO (D-06 literal) | probe failure; LOG prominently (Open Question 2) |
| pydantic `ValidationError` (array `message.content`) | NO | probe failure (Pitfall 4) |
All probes failed → `UnNamed` (D-02, permanent).

**Response parsing — both content shapes** (`OllamaClient.cs:115-140`): the C#
parser handles `content` as string AND as array of `{text}` parts. With the
`ollama` package, array content raises pydantic `ValidationError` INSIDE
`client.chat()` before compactor code sees it — the wrapper must catch it per
probe and treat it as a probe failure (Pitfall 4). Do NOT rely on attribute
access alone.

**Module conventions to copy from `compactor/scanner.py`:** module docstring
naming the requirements it satisfies (lines 1-8), `@dataclass` for result
types (lines 18-33), pure functions beside the I/O wrapper, type hints on
public signatures.

**Pure functions that live here (or in naming.py):** `select_probes(n, probe_count, margin)`
(RESEARCH "Code Examples" — D-12/D-13 graceful degradation) and the majority
vote (Pitfall 9: casefold-compare, ≥2 of 3 for P=3, unanimous for P<3,
`NoName` sentinel → `UnNamed` per Pitfall 8 recommendation).

---

### `compactor/naming.py` (utility, pure transform)

**Primary analog:** `C:/AnimalDetectorRoot/quickvalidator/ollama-batcher/Program.cs:403-416` (tracked)
**Style analog:** `C:/AnimalDetectorRoot/compactor/compactor/cull.py` (pure module: no I/O, no logging, pinned-contract docstring)

**SanitizeFileName pattern** (`Program.cs:403-416`) — mirror, then EXTEND:
```csharp
private static string SanitizeFileName(string s)
{
    var invalid = Path.GetInvalidFileNameChars();
    var cleaned = new StringBuilder();
    foreach (var c in s)
        if (!invalid.Contains(c))
            cleaned.Append(char.IsWhiteSpace(c) ? ' ' : c);
    return cleaned.ToString().Split(' ', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
           .Aggregate((a, b) => $"{a} {b}").Replace(" ", "-");
}
```
The C# version strips invalid chars + collapses whitespace + hyphenates spaces.
IDENT-05 requires TWO extensions the C# version lacks (RESEARCH Pattern 4):
strip INNER parentheses (keeps IDEM-01 marker detection unambiguous) and trim
trailing dots/spaces (Windows silently strips them on write — the filename on
disk would differ from the LLM's answer). Windows invalid set: `< > : " / \ | * ?`
+ control chars 0x00-0x1F.

**Pure-module style to copy from `compactor/cull.py:1-16`:** docstring states
the contract is "pinned, not incidental"; function is pure (no I/O, no clock,
no mutation of inputs). Fuzz-testable — `tests/test_naming.py` mirrors
`tests/test_cull.py` structure.

**Planner decision (RESEARCH Pattern 4 recommendation):** vote case-insensitively
(casefold + trim + collapse for comparison); record the winning name in the
casing of the FIRST response (chronological probe order) that matches — preserves
D-10 (LLM casing) while making the vote robust to casing drift.

---

### `compactor/pipeline.py` (service/orchestrator, file-I/O batch)

**Primary analogs:**
1. `C:/AnimalDetectorRoot/compactor/compactor/cli.py:123-154` — per-event error isolation (SAFE-02)
2. `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/app.py:41-91` — bounded retry on `(PermissionError, OSError)`

**Per-event error isolation pattern** (`cli.py:123-154`) — copy the loop shape
exactly; Phase 2's pipeline replaces the dry-run body with the atomic pass:
```python
# Per-event error isolation (SAFE-02): one bad event never aborts the run —
# it lands in the Errors section and the run continues.
for ev in events:
    try:
        ...  # Phase 2: resolve name -> compute keep-set -> rename-all -> delete-culled
    except Exception as exc:  # isolation boundary — record and continue
        errors.append(f"{ev.date_str} {ev.animal}: {exc}")
```

**Bounded retry pattern** (`app.py:41-91`, `_read_image_with_retry`) — the
ecosystem's established lock-retry shape (C9). Key elements: attempt counter
in log messages ("attempt %d/%d"), `time.sleep(delay)` between attempts,
catch `(PermissionError, OSError)` specifically, log-and-return-None (or
re-raise for the pipeline's per-event isolation) after exhaustion. RESEARCH
"Code Examples" provides the Python skeleton (`with_retry(fn, attempts=3, delay_s=0.25)`).
Constants live at module top (`app.py:34-38`: `SNAPSHOT_RETRY_COUNT = 10`,
`SNAPSHOT_RETRY_DELAY_MS = 250`) — mirror that placement.

**THE ordering invariant (RESEARCH Pattern 1 — the phase's whole point):**
per event: (1) RESOLVE NAME with zero filesystem mutation (D-01); (2) compute
keep-set purely (`select_kept` → `apply_gap_cap` → CULL-05 guards); (3) RENAME
ALL KEPT files to the marked format via `Path.replace()` (NOT `rename()` —
raises `FileExistsError` onto an existing target, verified); (4) DELETE CULLED
via `Path.unlink()`. Rename-before-delete is what makes filename-as-state
idempotency (IDEM-03) work and prevents C2 progressive over-cull. Rename order
within an event: chronological.

**Rename format composition** (RESEARCH "Code Examples", IDENT-04/C4):
```python
def marked_name(original_stem: str, species: str, name: str) -> str:
    prefix = original_stem.split(" ", 1)[0]   # YYYYMMDD_HH_MM_SS, byte-for-byte
    return f"{prefix} {species} ({name}).jpg"
```
`species` = `ev.animal` (the NORMALIZED label from the scanner). Round-trip
test required: `EVENT_FILENAME_RE.match(new_name)` succeeds and captured animal
group == `f"{species} ({name})"`.

**Idempotency filter (IDEM-01):** process only settled events whose label has
NO parentheses — `"(" in ev.animal`. Sanitized names never contain parentheses
(naming.py guarantee), so detection is unambiguous.

**Cat eligibility (Pitfall 6):** `ev.animal.lower() == "cat"` (case-insensitive
exact match on the already-normalized label). Non-cat labels → fixed `(No Name)`
marker, NO LLM call (D-11: `(UnNamed)` = failed cat ID, `(No Name)` = never-named species).

---

### `compactor/cull.py` (MOD — add `apply_gap_cap` pure function)

**Analog:** itself — `select_kept` (lines 29-75). New function follows the same
pure-module contract: docstring pins semantics, no I/O, no logging, no literal
gap constant.

**Reference implementation (RESEARCH Pattern 2, verified against live data):**
```python
def apply_gap_cap(timestamps, kept_idx, gap):
    """CULL-02 post-pass. `gap` = EVENT_GAP_SECONDS imported via the seam."""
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
`gap` MUST be the imported `EVENT_GAP_SECONDS` (via `compactor.grouping`) —
never a literal `120` (GROUP-02; `tests/test_seam.py:125-132` enforces this for
cull.py already). Empirical necessity: curve alone leaves 3/92 live events with
kept gaps >120s; the cap fixes all 3, adding back 7 images total.

**CULL-05 explicit guards** (RESEARCH "Code Examples" — `guarded_kept`):
only-image event → `[0]`; always add first and last index. Boundary protection
is emergent in `select_kept` but CULL-05 requires the explicit guard.

---

### `compactor/config.py` (MOD — new keys: `prompt_file`, `probe_margin`, `identify_retries`)

**Analog:** itself. Copy the established validation idioms exactly:

**Fail-fast validator idiom** (`config.py:57-63`):
```python
def _require_int(value, name, minimum=None):
    if not isinstance(value, int) or isinstance(value, bool):
        raise ConfigError(f"{name} must be an integer, got: {value!r}")
    if minimum is not None and value < minimum:
        raise ConfigError(f"{name} must be >= {minimum}, got: {value!r}")
    return value
```
New keys follow the same shape inside `validate_config` (lines 79-134):
`probe_margin` (int ≥ 0, D-12), `identify_retries` (int ≥ 0, D-02),
`prompt_file` (non-empty string path, D-08 — mirror the `ollama_model`
non-empty-string check at lines 128-129). Defaults applied in `load_config`
(lines 174-190) via `raw.get(key, default)` — the existing block already shows
the pattern for every reserved key.

**Dataclass extension** (`config.py:42-54`): add fields to `CompactorConfig`.
NOTE: every test that constructs `CompactorConfig` positionally/by-keyword
(`test_settling.py:61-72`, `test_parity.py:76-96`, `test_seam.py:201-216`)
will need the new fields — keyword construction means new fields need defaults
or all call sites update. Planner decision: give new dataclass fields defaults
where sensible to limit test churn, or update the three `_make_cfg`-style helpers.

---

### `compactor/cli.py` (MOD — `--apply` flag, apply path wiring)

**Analog:** itself. Existing structures to extend, not replace:

**Flag pattern** (`cli.py:64-80`): `parser.add_argument("--apply", action="store_true", ...)`
mirrors the existing `--verbose` store_true. Update the parser `description`
(lines 58-62) — it currently says "Phase 1: dry-run scan + cull-curve counts
only — no files are modified."

**Exit-code contract** (`cli.py:42-51`, `92-121`): 0 success / 1 config-usage /
2 unexpected; `_CleanArgumentParser.error` prints `compactor: usage error: ...`
and exits 1. The apply path must not change the contract — per-event errors
still land in the report's Errors section, not the exit code (lines 5-9 docstring).

**Dry-run flag flip** (`cli.py:159`): `dry_run=True,  # SAFE-01: Phase 1 has NO
--apply flag` becomes `dry_run=not args.apply`. The report formatter ALREADY
handles the APPLY branch (`report.py:82`: `"APPLY (files modified)"`) — Phase 1
shipped the formatter ahead of the write path.

**Pipeline wiring point** (`cli.py:123-154`): the per-event loop currently calls
`select_kept` for counts only. Phase 2 routes each settled+uncompacted event
through `pipeline.py`'s atomic pass here (or delegates the whole loop to the
pipeline module — planner decision; the isolation try/except shape is the pattern
either way).

---

### `compactor/report.py` (MOD — apply-mode fields)

**Analog:** itself. `EventRow` (lines 16-32) and `RunReport` (lines 35-45) are
plain dataclasses; `format_run_report` (lines 74-115) derives totals from rows.
Phase 2 adds renamed/culled/named counts (RESEARCH Open Question 4). The
`would_cull` field docstring (lines 20-25) already pins the SAFE-04 semantics
for Phase 2: skipped-in-progress events are shown but NOT counted in totals.
Totals derivation pattern (`report.py:97-100`): `sum(1 for r in report.events
if r.status == ...)` — extend with the new statuses/counts the same way.

---

### `compactor.json` / `pyproject.toml` (MOD — config)

**`compactor.json`:** add `prompt_file`, `probe_margin`, `identify_retries`
keys. Existing shape (lines 1-18) shows the convention: flat keys + nested
`ollama` object. The Ollama endpoint default `http://192.168.1.186:11434`
(D-05) is ALREADY in the file (line 12) and in `config.py:185` — no change needed there.

**`pyproject.toml:21`:** `dependencies = []` → `dependencies = ["ollama>=0.6,<0.7"]`
(D-07 pin). The install-order comment block (lines 10-20) documents the
two-step editable install — keep it accurate. **Per RESEARCH Package Legitimacy
Audit: a `checkpoint:human-verify` task is required before installing `ollama`**
(SUS verdict from the seam tool, not waived by researcher analysis).

---

### `identify_prompt.txt` (NEW — NO ANALOG FOUND)

No in-repo analog: the ecosystem embeds prompts in JSON
(`newdetector` `animals.json:prompttemplate`), but D-08/CLAUDE.md deliberately
chose a standalone text file (easier to edit/iterate; feedable to
ollama-batcher unchanged in Phase 3). Phase 2 ships the user's test prompt
verbatim (CONTEXT.md `<specifics>`): *"Look at the cat in this picture - if it
is organge return 'PUMPKIN' only if gray return 'FLUFFY' only.  if there is no
cat return 'NoName'"* — note "organge" is the user's spelling, recorded
verbatim. Planner decides location (default: next to the config, per RESEARCH
Open Question 3) and the `prompt_file` config key default.

---

### Test files

All test files share the bootstrap header — copy verbatim from any existing test
(e.g. `tests/test_cull.py:12-20`):
```python
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))
```

### `tests/test_gap_cap.py` (NEW) — analog: `tests/test_cull.py` (exact)

Pure-function contract test conventions (`test_cull.py:25-39`): module-level
`BASE = datetime(...)` fixed clock, `make_curve()` helper, `ts(offset_seconds)`
helper, class-per-concern grouping with docstrings naming the requirement
(CULL-02). Required cases (RESEARCH Pattern 2): synthetic slow-cadence region
(~60s cadence inside a ~6s event) produces kept gaps > gap → cap fills the span;
invariant assertion: every consecutive kept gap ≤ `EVENT_GAP_SECONDS` (imported,
never literal); idempotence (cap applied twice == once); edge cases (empty,
single, two images).

### `tests/test_naming.py` (NEW) — analog: `tests/test_cull.py` (exact)

Pure-function fuzz set for `sanitize_name`: invalid chars `< > : " / \ | * ?`
+ control chars stripped; inner parentheses stripped; trailing dots/spaces
trimmed; whitespace collapsed; empty-after-sanitize → planner-defined fallback
(vote treats empty as invalid, Pitfall 9); case preservation per D-10.

### `tests/test_identify.py` (NEW) — analog: `tests/test_settling.py` (role-match)

`test_settling.py:188-197` shows the monkeypatch idiom for proving a value is
derived from the IMPORTED constant, not a literal:
```python
monkeypatch.setattr(cfg_mod, "EVENT_GAP_SECONDS", 200)
```
NOTE the docstring lesson (lines 180-186): Python binds `from X import Y` at
import time — patch the CONSUMER module's binding, not the source's. For mocked
Ollama: inject a fake client/callable (no existing mocked-HTTP test in repo —
this is the first). Cases: probe selection (D-12 margin exclusion, D-13
graceful degradation n ≤ probe_count), majority vote (2/3 for P=3, unanimous
for P<3, casefold comparison), retry classification (D-06: ConnectionError/
TimeoutException retried ~3x; ResponseError/ValidationError NOT retried),
`NoName` sentinel → `UnNamed` mapping (Pitfall 8).

### `tests/test_idempotency.py` (NEW) — analog: `tests/test_settling.py` + `tests/test_no_modification.py` (exact)

Tempfile burst fixture pattern (`test_settling.py:54-58`, `test_no_modification.py:40-91`):
`tempfile.mkdtemp(prefix="compactor_..._")`, synthetic JPEG bytes
`b"\xff\xd8\xff\xe0" + b"\x00" * 100`, `shutil.rmtree(td, ignore_errors=True)`
teardown. IDEM cases: run pipeline twice on a synthetic dir → second run is a
complete no-op (manifest identical); marked events (parentheses in label) never
reprocessed; `(UnNamed)` vs `(No Name)` stay distinct (D-11); partial-rename
split (D-03) → marked cluster skipped, unmarked remainder processed.

### `tests/test_pipeline.py` (NEW) — analog: `tests/test_settling.py` + `tests/test_no_modification.py` (exact)

Atomic pass ordering proof: rename-before-delete (a mid-pass stop leaves marked
files + unmarked remainder, never culled-but-unmarked); CULL-05 guards
(only-image event keeps its image; boundaries kept); rename format round-trip
(`EVENT_FILENAME_RE.match(marked_name(...))` succeeds, animal group ==
`"<species> (<name>)"` — C4); `Path.replace()` used (not `rename()`);
non-event files (notes.txt, Arm logs) never touched (V4 scope discipline).

### `tests/test_apply_cli.py` (NEW) — analog: `tests/test_cli_errors.py` (exact)

Subprocess CLI helper (`test_cli_errors.py:30-44`):
```python
def _run_cli(args):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(_MONITORAPPWEB) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run([sys.executable, "-m", "compactor", *args],
        cwd=str(PROJECT_ROOT), env=env, capture_output=True, encoding="utf-8", timeout=120)
```
Plus the `_valid_config_dict` helper shape (lines 47-63) extended with the new
config keys. Cases: `--apply` end-to-end on a tempfile dir (exit 0, files
mutated as projected); dry-run default STILL byte-identical; `--apply` +
`--events-dir` override interaction (Open Question 5).

### `tests/test_no_modification.py` (MOD — Pitfall 7, DELIBERATE update)

The docstring (lines 8-10) is a contract: "any future phase that adds a write
path must consciously update this test — it must not start failing silently."
Split, do not delete: dry-run (no `--apply`) must STILL leave the dir
byte-identical (existing assertions preserved); add apply-path assertions
(mutations match the curve projection). The `_snapshot` manifest helper
(lines 31-37) and `burst_setup` fixture (lines 40-91) are reused as-is.

### `tests/test_seam.py` (MOD)

Extend `TestGapConstantPurity.test_no_literal_gap_in_compactor` (lines 125-132)
file list `("scanner.py", "cull.py", "grouping.py")` with any new module that
holds gap math (RESEARCH: "extend that assertion to any new module holding gap
math" — likely `pipeline.py` if it references the gap; `identify.py`/`naming.py`
should not). `TestSeamOnlyImportSite` (lines 150-158) needs NO change — it
globs all `compactor/*.py` and asserts offenders == `["grouping.py"]`, so new
modules are automatically covered.

---

## Shared Patterns

### Test bootstrap + synthetic fixtures
**Source:** every `tests/*.py` (bootstrap header); `MonitorAppweb/tests/test_events.py:32-79` and `tests/test_no_modification.py:40-91` (fixture shape)
**Apply to:** all 6 new test files
- sys.path bootstrap header (verbatim copy)
- Synthetic JPEG bytes: `b"\xff\xd8\xff\xe0" + b"\x00" * 100` (valid SOI + padding)
- `tempfile.mkdtemp(prefix="compactor_<suite>_")` + `shutil.rmtree(td, ignore_errors=True)` teardown
- Event filenames encode the test clock: `dt.strftime("%Y%m%d_%H_%M_%S") + f" {animal}.jpg"` (`test_settling.py:75-78`)
- Monkeypatch the CONSUMER module's binding when proving import-derived values (`test_settling.py:180-197`)

### Per-event error isolation (SAFE-02)
**Source:** `compactor/cli.py:123-154`
**Apply to:** `pipeline.py` (the per-event pass loop)
One bad event never aborts the run: `try/except Exception` per event → append
`f"{ev.date_str} {ev.animal}: {exc}"` to errors, record an error-status row, continue.

### Bounded retry on filesystem mutation (C9 / D-03)
**Source:** `MonitorAppweb/MonitorApp/app.py:41-91` (`_read_image_with_retry`)
**Apply to:** `pipeline.py` rename + delete operations
Catch `(PermissionError, OSError)`; attempt counter in log messages; sleep
between attempts; constants at module top (`app.py:34-38` placement convention).
D-03: a file locked mid-rename → leave partial, log, NO rollback.

### Exit-code contract (0/1/2, no tracebacks)
**Source:** `compactor/cli.py:42-51` (`_CleanArgumentParser`), `92-121`
**Apply to:** `cli.py` apply path; any new failure surface
Expected failures print `compactor: <kind>: <msg>` to stderr and return 1/2 —
never a raw traceback. Per-event errors do NOT change the exit code (a run with
errors still completed → 0).

### Config fail-fast validation
**Source:** `compactor/config.py:57-63` (`_require_int`), `79-134` (`validate_config`)
**Apply to:** new config keys (`prompt_file`, `probe_margin`, `identify_retries`)
Every invalid shape raises `ConfigError` naming the offending key; defaults
applied in `load_config` via `raw.get(key, default)`.

### Seam discipline (GROUP-01/02)
**Source:** `compactor/grouping.py` (the only MonitorApp import site); `tests/test_seam.py:125-132, 150-158`
**Apply to:** `cull.py` (gap cap imports `EVENT_GAP_SECONDS` via the seam), `pipeline.py` (imports `EVENT_FILENAME_RE` via the seam if needed)
No literal `120` anywhere; no MonitorApp import outside `grouping.py` (the
seam test globs automatically — new modules are covered for free).

### Rename mechanism
**Source:** RESEARCH Anti-Patterns (empirically verified)
**Apply to:** `pipeline.py`
`Path.replace()` (atomic overwrite, `MoveFileEx(MOVEFILE_REPLACE_EXISTING)`) —
NEVER `Path.rename()` (raises `FileExistsError` onto an existing target).

---

## No Analog Found

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| `identify_prompt.txt` | config/data | — | New file type for this repo. Ecosystem convention embeds prompts in JSON (`newdetector animals.json:prompttemplate`); D-08/CLAUDE.md deliberately chose a standalone text file instead. Use RESEARCH.md Open Question 3 (default: next to the config) and ship the user's verbatim test prompt from CONTEXT.md `<specifics>`. |

Partial-analog note: `tests/test_identify.py` (mocked Ollama) has no existing
mocked-HTTP test in the repo — the monkeypatch conventions from
`tests/test_settling.py:188-197` are the closest, but the fake-client injection
design is new ground (planner discretion).

## Metadata

**Analog search scope:** `C:/AnimalDetectorRoot/compactor` (tracked: compactor/*.py, tests/*.py, compactor.json, pyproject.toml); `C:/AnimalDetectorRoot/MonitorAppweb` (tracked: MonitorApp/app.py, MonitorApp/grouping.py, tests/test_events.py); `C:/AnimalDetectorRoot/quickvalidator` (tracked: ollama-batcher/Program.cs); `C:/AnimalDetectorRoot/newdetector` (tracked: Modules/Detection/OllamaClient.cs, ResponseParser.cs)
**Files scanned:** 20 source/test files read first-hand + 3 C# ecosystem references
**Tracked-source gate:** all named analogs verified via `git ls-files` in their respective repos — no mirror/install paths emitted
**Pattern extraction date:** 2026-12-17
