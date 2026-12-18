# Phase 3: Web Compatibility & Prompt Testing - Pattern Map

**Mapped:** 2026-12-17
**Files analyzed:** 6
**Analogs found:** 6 / 6 (all analog paths verified git-tracked via `git ls-files` from repo root `C:/AnimalDetectorRoot`)

RESEARCH.md does not exist for this phase (research skipped by user decision). All file lists and constraints come from `03-CONTEXT.md` (decisions D-01..D-06, `<canonical_refs>`, `<code_context>`).

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/grouping.py` (modify — additive helper only, D-01) | utility (pure logic) | transform | itself: `normalize_animal_label` (lines 50-71) | exact |
| `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/app.py` (modify — add `species` field to `/api/events` + re-export) | controller | request-response | itself: `api_events` (lines 287-325), re-export block (lines 18-26) | exact |
| `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/templates/timeline.html` (modify — icon/highlight consume `entry.species`) | component (Jinja + vanilla JS) | request-response (fetches `/api/events`) | itself: highlight/icon block (lines 592-599), `getAnimalIcon` (lines 509-522) | exact |
| `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/templates/dashboard.html` (modify — same consumption) | component (Jinja + vanilla JS) | request-response | itself: `getAnimalIcon` (lines 360-372), `refreshLastEvent` (lines 281-289) | exact |
| `C:/AnimalDetectorRoot/MonitorAppweb/tests/test_species.py` (new — or extend `test_events.py`; planner discretion) | test | CRUD (HTTP API assertions) + pure-function unit tests | `C:/AnimalDetectorRoot/MonitorAppweb/tests/test_events.py` | exact |
| `C:/AnimalDetectorRoot/compactor/README.md` (new — "Prompt development" section, D-05/D-06) | utility (documentation) | n/a (doc) | `C:/AnimalDetectorRoot/quickvalidator/results/README.md` (contract-doc tone) + root `C:/AnimalDetectorRoot/README.md` (style) | role-match |

**Placement note (planner discretion per D-02):** the species helper may extend `grouping.py` additively OR land in a new `MonitorApp/species.py` module. Either way the analog pattern is `normalize_animal_label`'s pure-function shape, and if a new module is created, `app.py` must import it the way it imports grouping (lines 18-26 pattern). `grouping.py` must NOT otherwise change (Phase 2 D-09 lock: never strip parentheticals in grouping).

---

## Pattern Assignments

### 1. `MonitorAppweb/MonitorApp/grouping.py` (utility/transform — additive species helper)

**Analog:** `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/grouping.py` itself — `normalize_animal_label` is the canonical pure-label-function in this module. The new helper must parse the OUTPUT of `normalize_animal_label` (prefix before `(`), never modify labels.

**Pure-function shape** (lines 50-71) — copy this docstring + guard-clause style:
```python
def normalize_animal_label(label):
    """Collapse known detector label variants to their base label.

    WHY: ... (long WHY block explaining the contract)
    """
    lowered = label.lower()
    for suffix in ANIMAL_LABEL_VARIANT_SUFFIXES:
        if lowered.endswith(suffix) and len(label) > len(suffix):
            # Preserve the original case of the base label.
            return label[: -len(suffix)]
    return label
```

**Module import constraint** (lines 11-20): the module docstring pins "This module imports ONLY: re, os, datetime, pathlib.Path, and MonitorApp.config. Keep it that way — it is the grouping seam (GROUP-01)." A species helper (pure string parsing) must honor this — no new imports beyond what's already there.

**Existing constants the helper interacts with** (lines 36-47): `EVENT_FILENAME_RE` captures `(.+?)\.jpg$` so `cat (MrWhiskers)` arrives as the `animal` label; `ANIMAL_LABEL_VARIANT_SUFFIXES = ("_consensus",)`.

**Helper contract (from D-02):** input = normalized label; output = species prefix before `(`, casefold-tolerant; legacy labels without `(` return the label itself unchanged (WEB-01 additive guarantee). Suggested semantics the planner should pin in the task: `"cat (Mr Whiskers)" -> "cat"`, `"cat" -> "cat"`, case-insensitive matching in the JS consumers.

---

### 2. `MonitorAppweb/MonitorApp/app.py` (controller — expose `species` on `/api/events`)

**Analog:** `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/app.py` itself.

**Re-export block** (lines 14-26) — the additive convention when grouping symbols move/extend:
```python
# Re-export: grouping logic moved verbatim to MonitorApp.grouping (compactor
# Plan 01-01, D-01) so the compactor can import the EXACT algorithm without
# Flask. These names stay importable from MonitorApp.app for backward compat
# (MonitorAppweb tests, any external consumer).
from MonitorApp.grouping import (  # noqa: F401
    EVENT_GAP_SECONDS,
    EVENT_FILENAME_RE,
    ANIMAL_LABEL_VARIANT_SUFFIXES,
    normalize_animal_label,
    enumerate_events,
    group_events,
    _make_cluster,
)
```
If the species helper lands in `grouping.py`, add it to this list; if it lands in a new module, mirror this import style.

**Core pattern — `/api/events` cluster entry construction** (lines 287-325). The `species` field is added HERE (additive; `animal` unchanged):
```python
@app.route("/api/events")
def api_events():
    """Return JSON array of time-clustered event groups + arm action markers."""
    if not Path(config.EVENTS_DIR).exists():
        return jsonify([]), 200

    entries = enumerate_events()
    clusters = group_events(entries)
    ...
    cluster_entries = []
    for c in clusters:
        cluster_entries.append({
            "id": c["id"],
            "start_ts": c["start_ts"],
            "end_ts": c["end_ts"],
            "animal": c["animal"],
            "event_count": c["event_count"],
            "last_modified": c["last_modified"],
            "_dt": datetime.fromisoformat(c["last_modified"]),
        })
    ...
    # Strip internal _dt key before returning JSON
    result = []
    for e in all_entries:
        out = {k: v for k, v in e.items() if not k.startswith("_")}
        result.append(out)
    return jsonify(result), 200
```
Notes for the executor: arm-action entries have NO `animal`/`species` keys (templates already branch on `entry.type === 'arm'`), so adding `species` only to cluster entries is consistent with existing shape. The `_`-prefix strip (line 322) means a key named `species` passes through untouched.

---

### 3. `MonitorAppweb/MonitorApp/templates/timeline.html` (component — icon/highlight fix)

**Analog:** itself. Two blocks consume the animal string today; both must resolve species via the new `entry.species` field (server-side source of truth, D-02) while keeping full-label display exactly as-is (WEB-02 already satisfied by line 604).

**Current icon/highlight logic** (lines 592-604 inside `renderEvents`) — this is the code the species fix touches:
```javascript
const animalLower = (entry.animal || '').toLowerCase();
const isOpossum = /opossum/.test(animalLower);
const isRaccoon = /raccoon|racoon/.test(animalLower);
const isFerret = /ferret/.test(animalLower);
const highlight = (isOpossum || isRaccoon || isFerret) ? ' highlight' : '';
const iconHtml = isOpossum
    ? '<img src="/opossum-icon.jpg" alt="opossum" class="animal-icon" width="24" height="24">'
    : getAnimalIcon(entry.animal);
htmlParts.push(
    '<div class="event-row animal-event' + highlight + '" data-id="' + entry.id + '" ...>' +
    ...
    '  <span class="event-animal">' + entry.animal.toUpperCase() + '</span>' +   // line 604 — full-label render, DO NOT CHANGE
    ...
```
Bug being fixed: for `cat (mrwhiskers)`, `/cat/.test("cat (mrwhiskers)")` still matches `cat` — but for labels where the species is NOT a substring-safe prefix (and for highlight correctness generally), the regexes match against the FULL label including the name; e.g. a cat named "Raccoon" or "Opossum" would mis-icon/mis-highlight. Resolve species from `entry.species` (with legacy fallback to `entry.animal` for arm entries/missing field — keep WEB-01 additive).

**`getAnimalIcon`** (lines 509-522) — the emoji-mapping table; the species field feeds the same function:
```javascript
function getAnimalIcon(animal) {
    const a = (animal || '').toLowerCase();
    if (/cat|persian|tabby|kitten/.test(a)) return '🐱';   // cat
    ...
    return '🦊';   // fox (wild-animal generic)
}
```

---

### 4. `MonitorAppweb/MonitorApp/templates/dashboard.html` (component — same fix, duplicated logic)

**Analog:** itself.

**Duplicated `getAnimalIcon`** (lines 360-372) — near-identical to timeline's copy (minor differences: opossum emoji differs, fewer alternates). The D-02 rationale is that a single server-side species source fixes both templates without de-duplicating the JS:
```javascript
function getAnimalIcon(animal) {
    const a = (animal || '').toLowerCase();
    if (/cat|persian|tabby|kitten/.test(a)) return '🐱';   // cat
    ...
    if (/opossum/.test(a)) return '🐀';                  // sheep (marsupial-like fallback)
    ...
}
```

**`refreshLastEvent` consumer** (lines 281-289) — the second place the raw animal string drives icon selection:
```javascript
const lastAnimal = events.find(e => e.type !== 'arm');
if (lastAnimal) {
    const icon = getAnimalIcon(lastAnimal.animal);
    const isOpossum = /opossum/.test((lastAnimal.animal || '').toLowerCase());
    const iconHtml = isOpossum
        ? '<img src="/opossum-icon.jpg" alt="opossum" style="width:16px;height:16px;vertical-align:middle;margin-right:2px">'
        : icon;
    const timeStr = formatTimeForNav(lastAnimal.start_ts || lastAnimal.timestamp);
    el.innerHTML = `${iconHtml} ${lastAnimal.animal} · ${timeStr}`;   // full label render — keep as-is
}
```

---

### 5. `MonitorAppweb/tests/test_species.py` (test — D-03 regression suite)

**Analog:** `C:/AnimalDetectorRoot/MonitorAppweb/tests/test_events.py`.

**Header/path convention** (lines 1-16):
```python
"""Tests for ... """

import os
import sys
import tempfile
from pathlib import Path

import pytest

# Ensure project root is on the path so `MonitorApp` package is importable
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
```

**tempfile + monkeypatch fixture** (lines 32-79) — the D-03 convention to mirror; rename/extend for synthetic `<species> (<name>)` filenames:
```python
@pytest.fixture()
def tmp_events_dir(monkeypatch):
    """Create a temporary directory populated with synthetic event files. ..."""
    td = tempfile.mkdtemp(prefix="monitorapp_events_")
    jpeg_data = b"\xff\xd8\xff\xe0" + b"\x00" * 100  # >=200 bytes
    event_names = [
        "20261112_04_58_46 opossum.jpg",
        ...
    ]
    for n in event_names:
        (Path(td) / n).write_bytes(jpeg_data)
    from MonitorApp import config as cfg
    monkeypatch.setattr(cfg, "EVENTS_DIR", td)
    yield td
    # teardown -- best-effort cleanup on Windows
    try:
        import shutil
        shutil.rmtree(td, ignore_errors=True)
    except Exception:
        pass
```

**Client fixtures** (lines 19-29): `app` imports `from MonitorApp.app import app`; `client` returns `app.test_client()`.

**Pure-unit test class style** (lines 302-328, `TestGroupEvents`): a `_make_entry(ts_str, animal=...)` static helper builds entry dicts; tests import from `MonitorApp.app` (e.g. `from MonitorApp.app import group_events`) inside the test method.

**API-level assertion style** (lines 499-522, `TestConsensusLabelGrouping`): `client.get("/api/events")` → filter clusters by `"event_count" in e` → assert on `c["animal"]`. The new suite mirrors this for `c["species"]`.

**Required D-03 coverage (from CONTEXT):** (a) grouping parity unhurt on real test folder; (b) legacy `<species>` labels behave exactly as before; (c) `<species> (<name>)` labels parse to right species; (d) `(UnNamed)` / `(No Name)` markers survive normalization. Note the filename regex allows spaces in the label group, so filenames like `20261212_23_39_00 cat (Mr Whiskers).jpg` are valid fixtures.

---

### 6. `compactor/README.md` (documentation — "Prompt development" section)

**Analog:** no README exists in `C:/AnimalDetectorRoot/compactor` (verified: `ls` shows no README; `git ls-files` shows only root `README.md`, `FeederMachine/Readme.txt`, `quickvalidator/results/README.md`). Closest tone analog: `quickvalidator/results/README.md` (imperative contract doc: "DO NOT REWRITE", explicit facts). Style analog: root `README.md` (`# Title`, `## Overview`, `## Projects in this Repository` heading style).

**The README must document EXISTING code faithfully (D-05) — these are the load-bearing excerpts:**

**Vote contract** — `C:/AnimalDetectorRoot/compactor/compactor/identify.py::majority_vote` (lines 87-119). Facts the doc must state:
- The ENTIRE response text is the vote — no name-extraction parsing. A chatty answer like "The cat is Mr Whiskers." becomes the name verbatim (sanitized).
- Threshold: `threshold = (len(raw_names) // 2) + 1` — 2-of-3 for three probes.
- Comparison key is `sanitized.casefold()`; winner casing = first chronological matching response (D-10).
- Different wordings split votes → `UNNAMED`; casing/whitespace do NOT.
```python
    threshold = (len(raw_names) // 2) + 1
    ...
    for raw in raw_names:
        sanitized = sanitize_name(raw) if raw is not None else ""
        if not sanitized:
            continue  # an empty-after-sanitize vote is invalid (IDENT-05)
        key = sanitized.casefold()
        if key in NO_NAME_SENTINELS:
            key = UNNAMED.casefold()
            sanitized = UNNAMED
        counts[key] = counts.get(key, 0) + 1
```

**Sentinels** — `identify.py` lines 44-50 and 23-27:
```python
UNNAMED = "UnNamed"
NO_NAME_SENTINELS = frozenset({"noname"})
```
`NoName` (casefolded) maps to `UnNamed` for a cat event (D-11/pitfall 8). Threshold-not-met → `UnNamed`. The doc must keep `(UnNamed)` (failed identification) distinct from the pipeline's `(No Name)` (species never named).

**Sanitization limits the prompt must respect** — `C:/AnimalDetectorRoot/compactor/compactor/naming.py` (lines 32-64):
```python
MAX_NAME_LENGTH = 64
_WINDOWS_INVALID = set('<>:"/\\|*?')

def sanitize_name(raw: str) -> str:
    ...  # 1. strip Windows-invalid + control chars 0x00-0x1F
    # 2. strip inner parentheses (IDEM-01 marker unambiguity)
    s = s.replace("(", "").replace(")", "")
    # 3. collapse whitespace runs to a single space and trim the ends
    s = " ".join(s.split())
    # 4. trim trailing dots and trailing spaces
    s = s.rstrip(". ")
    # 5. truncate to MAX_NAME_LENGTH
    return s[:MAX_NAME_LENGTH]
```
Key doc facts: spaces are LEGAL and preserved (lines 19-24: deliberate deviation from the C# hyphenating analog — "Do not 'fix' this"); parentheses are stripped (so the prompt should never ask for parenthesized output); 64-char cap.

**Response-shape handling** — `identify.py::_extract_content_text` (lines 140-168): content may be a string OR array of `{text}` parts (D-07); `think=False`, one `chat()` call per probe (`_probe_call_kwargs` lines 189-204: `stream: False`, `think: False`, `keep_alive` from config).

**Prompt-file wiring (closes TEST-01 with this doc)** — `C:/AnimalDetectorRoot/compactor/compactor/config.py` (lines 161-174) and `identify.py::load_prompt_text` (lines 281-298): a relative `prompt_file` (default `"identify_prompt.txt"`, config.py line 58/248) resolves against the CONFIG FILE'S parent directory, not the cwd. The README shows feeding `identify_prompt.txt` to the compactor via the `prompt_file` config key, unchanged.

**Current prompt file content** — `C:/AnimalDetectorRoot/compactor/identify_prompt.txt` (single line, the ternary PUMPKIN/FLUFFY/NoName test prompt):
```
Look at the cat in this picture - if it is organge return 'PUMPKIN' only if gray return 'FLUFFY' only.  if there is no cat return 'NoName'
```

**Exact ollama-batcher invocation (TEST-02, D-04 — tool used AS-IS):** CLI contract from `C:/AnimalDetectorRoot/quickvalidator/ollama-batcher/Program.cs` (lines 137-142):
```
Usage: ollama-batcher --folder <path> --prompt "text" --model <name>
  --folder   Path to folder containing JPG images (required)
  --prompt   Text prompt to send with each image (required)
  --model    Ollama model name (default: qwencritter25)
```
Working invocation (verified exe location `C:/AnimalDetectorRoot/quickvalidator/ollama-batcher/bin/Debug/net10.0/ollama-batcher.exe` exists; the stale `.bat` uses the same exe with `C:\code\...` paths — README gives the corrected form WITHOUT touching the .bat files):
```
C:\AnimalDetectorRoot\quickvalidator\ollama-batcher\bin\Debug\net10.0\ollama-batcher.exe --folder <small test folder> --prompt "<contents of identify_prompt.txt>" --model qwencritter25
```
**Documentation-fidelity traps the executor must NOT get wrong (D-04 = no C# changes):**
- The batcher HARDCODES the endpoint `http://127.0.0.1:11434/api/chat` (Program.cs line 279) — there is NO endpoint flag. The README must not imply `--endpoint` exists or claim the batcher hits `192.168.1.186`. If the user's Ollama runs on the LAN host, the doc should note the batcher expects a local Ollama (or local port-forward) while the compactor's config endpoint default is `http://192.168.1.186:11434` (config.py line 243). CONTEXT's "use these" note about the endpoint applies to the COMPACTOR config, not the batcher CLI.
- The batcher writes results to hardcoded `C:\code\quickvalidator\results\<runNumber>` (Program.cs lines 51, 221) — a stale path. The README may mention this as a known wart (planner discretion) but must not plan a fix.
- The prompt is INLINE TEXT ONLY — the user pastes the prompt file contents into `--prompt`; there is no `--prompt-file` flag and the planner must NOT add one (D-04).
- Test-folder assembly guidance (from `C:\AnimalDetectorRoot\events`, 6,183 files; refresh source `E:\events`) is manual/user-hand — doc guidance only.

---

## Shared Patterns

### Pure-function + WHY-docstring convention (MonitorAppweb Python)
**Source:** `MonitorAppweb/MonitorApp/grouping.py` (lines 50-71); mirrored in compactor `identify.py`/`naming.py` module docstrings.
**Apply to:** the new species helper and its tests.
Pattern: module-level pure function, long docstring with a `WHY:` block, guard clauses returning the input unchanged for non-matching cases, zero new imports.

### Additive-only API change (WEB-01 guarantee)
**Source:** `MonitorAppweb/MonitorApp/app.py::api_events` (lines 300-310).
**Apply to:** the `species` field addition.
Pattern: add a new key to the cluster-entry dict; never rename/remove/retype `animal`; legacy labels produce a `species` value identical in meaning to today's behavior.

### pytest tempfile + monkeypatch fixture convention
**Source:** `MonitorAppweb/tests/test_events.py` (lines 32-79, 433-474).
**Apply to:** `test_species.py`.
Pattern: `tempfile.mkdtemp(prefix="monitorapp_*_")` → write synthetic JPEG-header bytes (`b"\xff\xd8\xff\xe0" + b"\x00" * 100`) named per `EVENT_FILENAME_RE` → `monkeypatch.setattr(cfg, "EVENTS_DIR", td)` → yield → `shutil.rmtree(td, ignore_errors=True)` teardown.

### Server-side parsing as single source of truth (D-02)
**Source:** CONTEXT D-02 rationale; both templates duplicate `getAnimalIcon()` (timeline.html:509, dashboard.html:360).
**Apply to:** species resolution — parse server-side in Python, expose via `/api/events`, consume in both templates' JS. No JS-side label parsing, no JS build/test harness exists.

### Doc-faithfulness (D-05)
**Source:** `compactor/compactor/identify.py`, `compactor/compactor/naming.py` (excerpts above).
**Apply to:** README "Prompt development" section — every contract claim must trace to the cited code lines; do not document intuition.

## No Analog Found

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| `compactor/README.md` | documentation | n/a | No README exists inside the compactor project; role-match analogs are the root `README.md` (heading style) and `quickvalidator/results/README.md` (contract-doc tone). Content is sourced from the code excerpts above, not from a template. |

## Metadata

**Analog search scope:** `MonitorAppweb/MonitorApp/` (grouping.py, app.py, config.py, templates/), `MonitorAppweb/tests/`, `compactor/compactor/` (identify.py, naming.py, config.py), `compactor/` root, `quickvalidator/` (Program.cs, quickvalidator.bat, results/README.md), repo-root `README.md`.
**Files scanned:** 14 (all read analogs verified git-tracked from repo root `C:/AnimalDetectorRoot`; no gitignored mirrors involved).
**Pattern extraction date:** 2026-12-17

## Hard Constraints Checklist (for planner)

- [ ] `grouping.py` modified ONLY additively (species helper) — D-01; grouping algorithm and `normalize_animal_label` untouched — Phase 2 D-09.
- [ ] `animal` field in `/api/events` JSON unchanged; `species` is an added key — WEB-01.
- [ ] Full-label display (`entry.animal.toUpperCase()` timeline.html:604, dashboard `lastAnimal.animal` line 289) unchanged — WEB-02 already satisfied.
- [ ] No changes to `quickvalidator/` (C#, .bat files) — D-04.
- [ ] `identify_prompt.txt` is NOT rewritten (it is the TEST-01 artifact and the current test prompt) — D-06 documents it as-is.
- [ ] `(UnNamed)` vs `(No Name)` distinction preserved in all docs/tests — Phase 2 D-11.