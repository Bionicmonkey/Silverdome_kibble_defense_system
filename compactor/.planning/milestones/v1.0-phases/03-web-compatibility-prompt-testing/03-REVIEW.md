---
phase: 03-web-compatibility-prompt-testing
reviewed: 2026-12-18T04:55:14Z
depth: standard
files_reviewed: 6
files_reviewed_list:
  - C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/species.py
  - C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/app.py
  - C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/templates/timeline.html
  - C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/templates/dashboard.html
  - C:/AnimalDetectorRoot/MonitorAppweb/tests/test_species.py
  - C:/AnimalDetectorRoot/compactor/README.md
findings:
  critical: 0
  warning: 4
  info: 8
  total: 12
  necessity: 0
status: issues_found
---

# Phase 03: Code Review Report

**Reviewed:** 2026-12-18T04:55:14Z
**Depth:** standard
**Files Reviewed:** 6
**Status:** issues_found

## Summary

Reviewed the Phase 3 deliverable (commits ddfa5eb, 2056a22, d184ed8; diff range `01b060d..HEAD`) at standard depth: per-file analysis plus verification of every cross-file claim. No structural findings were provided, so all findings below are narrative (AI reviewer) findings from direct code review.

**What the phase changed (verified against the diff):** a new pure `extract_species` helper (species.py, 63 lines), one additive `"species"` field on `/api/events` cluster entries (app.py:311), species-fed icon/highlight resolution with legacy `animal` fallback in both templates (2 lines each), a 13-test hermetic suite (test_species.py), and prompt-development documentation (README.md, 79 lines). `grouping.py` is confirmed untouched (byte-identical claim holds — it is absent from the diff).

**Verified sound:**
- `extract_species` logic is correct for every documented contract case (legacy labels verbatim, first-paren split, case preservation, empty/prefix-paren guards). The `startswith('(')` guard defends data crossing a trust boundary (`events/` is written by the detector, the compactor, and users), so per the necessity rubric it is explicitly NOT an impossible-state guard finding — necessity count is 0 after applying the rubric's evidence rule.
- The template changes introduce no XSS and no rendering regression: `species` is used only for regex tests and constant icon selection; the `<img>` tags are static strings. The change actually *fixes* a latent false positive — a cat named e.g. `cat (Opossum Pete)` no longer matches `/opossum/` against the full label (old behavior highlighted it as an opossum; new behavior correctly uses species `cat`).
- All README line-number citations were verified against the actual sources and are accurate: Program.cs:279 (endpoint), 51-52 (results root), 44-48 (empty folder), 74-78 (per-image FAILED), 137-142 (flags), 221-225 (run number); config.py:161-174 (`resolve_prompt_file`); identify.py:87-119 (`majority_vote`), 44-50 (sentinels), 281-298 (`load_prompt_text`); naming.py:32-64 (`sanitize_name`, MAX_NAME_LENGTH=64). The cited exe path, `C:\code\quickvalidator\results` root, endpoint default `http://192.168.1.186:11434` (config.py:243), and the .bat wrappers' stale `C:\code` paths all exist/are accurate as described.
- Test execution: all 13 test_species.py tests pass; the full MonitorAppweb suite is 51 passed / 5 failed — and all 5 failures are provably pre-existing (the asserted strings `filterAnimal`, `showEventDetail`, `event-detail`, `scrollY`, `Feeder Dashboard` are identically absent at diff_base and HEAD; the phase diff touches only icon lines; the feature-removal commit 84831d9 is an ancestor of diff_base). See IN-08.

**Key concerns:** one introduced documentation inaccuracy with behavioral consequences (WR-01), and three provable pre-existing defects in the changed template/polling code that the phase touched adjacent lines without addressing (WR-02 XSS vector, WR-03 timeline staleness, WR-04 viewer-closes-on-restore). None are phase-introduced regressions; none rise to BLOCKER for a single-user LAN deployment, but WR-02/03/04 should be triaged.

## Narrative Findings (AI reviewer)

### Warnings

### WR-01: README misstates the vote threshold basis — "probes_sent" vs. responses actually received

**File:** `C:/AnimalDetectorRoot/compactor/README.md:14` (also line 72)
**Issue:** The README states "Threshold = `(probes_sent // 2) + 1` — 2-of-3 for three probes, unanimity for one or two" and (line 72) "exactly `threshold` ... matching responses win". Neither matches the code. `majority_vote` computes `threshold = (len(raw_names) // 2) + 1` (identify.py:102) where `raw_names` is the list of *successfully received* responses — `identify_event` appends only non-`None` probe results (identify.py:273-278), so probes that were sent but failed (timeout, non-retryable error) are excluded before the threshold is computed. Concrete divergence: 3 probes sent, 1 fails → threshold is 2 over 2 survivors → both remaining responses must match; the README's "2-of-3" implies one dissenter is tolerated, but with 2 survivors a single dissenter yields UnNamed. Also "exactly threshold ... win" is wrong: the check is `count >= threshold` (identify.py:117), so 3/3 wins too. (identify.py's own docstring at lines 95-96 carries the same "probes actually sent" inaccuracy, but identify.py is outside this phase's scope — the README is the phase deliverable.)
**Fix:**
```markdown
- Threshold = `(responses_received // 2) + 1`, where responses_received counts
  probes that returned parseable text — failed probes are dropped before voting
  (identify.py:273-278). All 3 probes succeeding: 2-of-3. If a probe fails, the
  threshold applies to survivors (2 survivors → both must match, else UnNamed).
- At least `threshold` matching responses win (`count >= threshold`, identify.py:117).
```

### WR-02: Stored XSS vector — event `animal` label interpolated into innerHTML unescaped (pre-existing; phase touched adjacent lines)

**File:** `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/templates/timeline.html:605`; `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/templates/dashboard.html:289`
**Issue:** Both templates build HTML by string concatenation and inject it via `innerHTML`: timeline line 605 `'<span class="event-animal">' + entry.animal.toUpperCase() + '</span>'` and dashboard line 289 ``el.innerHTML = `${iconHtml} ${lastAnimal.animal} · ${timeStr}` ``. `entry.animal` originates from the filename captured by `EVENT_FILENAME_RE`'s `(.+?)` group (grouping.py:36) — data crossing a filesystem trust boundary (`events/` is written by the detector process, the compactor, and users following the README's copy-only test-folder workflow). `<` and `>` are legal in Windows filenames, so a file named `20261212_23_39_00 <img src=x onerror=alert(1)>.jpg` executes script in every viewer's browser (stored XSS; `.toUpperCase()` does not neutralize tag syntax). The compactor sanitizes LLM-generated names (naming.py:36 strips `<>`), but detector-written and manually copied files are not sanitized. The Phase 3 icon changes themselves are XSS-clean (species feeds only regex tests and constant icons), but the phase modified the immediately adjacent lines without addressing this. Exploitability is low for a single-user LAN deployment (requires local FS write access, which already implies broader host compromise), hence Warning rather than Critical.
**Fix:** Escape before interpolation in both templates:
```js
function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c =>
        ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
// timeline.html:605
'<span class="event-animal">' + escapeHtml(entry.animal).toUpperCase() + '</span>'
// dashboard.html:289
el.innerHTML = `${iconHtml} ${escapeHtml(lastAnimal.animal)} · ${timeStr}`;
```
(Or build the row with `document.createElement` + `textContent`, which escapes by construction.)

### WR-03: Timeline auto-refresh diff is keyed on non-unique/missing ids — same-date events and arm actions never re-render (pre-existing)

**File:** `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/templates/timeline.html:815-818` (with `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/grouping.py:179` and `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/app.py:138-143` as evidence)
**Issue:** `hasNewEvents` compares entries by `e.id`, but (a) cluster `id` is the *date string* (`_make_cluster`: `"id": cluster[0]["date_str"]`), so every cluster on the same date shares one id — a new event or updated `event_count` on an already-cached date is never detected as new; and (b) arm-action entries have no `id` key at all (`parse_arm_logs` returns type/action/timestamp/datetime), so their `e.id` is `undefined`; once any arm entry is cached, `cachedIds` contains `undefined` and every subsequent arm action compares as "not new". Net effect: after the first poll, the timeline only re-renders when an event from a brand-new *date* appears; same-day detections and arm actions silently go stale despite the 10s poll cycle. Provable from the code; not introduced by Phase 3 (the polling block is outside the diff), but it degrades the very display the species field feeds.
**Fix:** Give arm entries a stable id server-side (app.py:138, e.g. `"id": f"arm_{ts}_{action_type}"`) and diff on a composite signature client-side:
```js
function sig(e) { return e.id + '|' + (e.start_ts || '') + '|' + (e.event_count || ''); }
function hasNewEvents(newEvents) {
    const cached = new Set(cachedEvents.map(sig));
    return newEvents.some(e => !cached.has(sig(e)));
}
```

### WR-04: Poll "restore viewer" path actually CLOSES the expanded viewer; bare-date toggle branch is dead code (pre-existing)

**File:** `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/templates/timeline.html:641-656, 831-839`
**Issue:** Two related defects in `showImageViewer`/`pollEvents`. (1) Dead branch: lines 641-646 (`if (currentExpandedId === dateStr)`) can never fire — `currentExpandedId` is always `null` or the composite `date|start|end` key (line 656), while `dateStr` is a bare date from `data-id` (line 602) or `currentExpandedId.split('|')[0]` (line 797); a composite key never equals a bare date. (2) Live bug: when a re-render is triggered while the user has an event expanded, `pollEvents` calls `showImageViewer(expandedEventId, expandedStartTs, expandedEndTs)` (line 835) with the three parts split back out of the composite key (lines 797-799); the recomputed `eventKey` (line 649) is therefore *identical* to the still-set `currentExpandedId`, so the toggle-off branch at lines 650-654 fires: the viewer is hidden and `currentExpandedId` reset — the opposite of the comment "Restore viewer for expanded event if it still exists in new data". The image DOM survives `renderEvents` (only `#days-row` is rebuilt), so the correct restore is a no-op; instead the user's open viewer closes the first time a new-date event arrives (see WR-03 for when re-renders actually happen).
**Fix:** Delete the dead bare-date branch (641-646), and make the restore path not go through the toggle: since `renderEvents` does not touch `#image-viewer`, simply skip the `showImageViewer` call when the viewer is still visible and `currentExpandedId` is unchanged — or add a `forceOpen` parameter that bypasses both toggle-off checks.

### Info

### IN-01: `getAnimalIcon` duplicated and diverged across templates; unreachable opossum branch; wrong comment

**File:** `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/templates/timeline.html:509-522`; `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/templates/dashboard.html:360-372`
**Issue:** The same icon-mapping function exists in two copies that have already diverged: timeline matches `rat`, `otter`, `raven`; dashboard does not. Dashboard's opossum branch is annotated `return '🐀'; // sheep (marsupial-like fallback)` — 🐀 is a rat, and timeline uses 🐾 for the same species. Additionally, in BOTH templates the opossum branch inside `getAnimalIcon` is unreachable: callers test `/opossum/` on the same lowercased string first and substitute a static `<img>` tag, so `getAnimalIcon` never sees an opossum match. Phase 3 edited both copies identically (species-fed source), perpetuating the duplication.
**Fix:** Sync the pattern lists (or extract one shared helper served as a static JS file / Jinja include), fix the "sheep" comment, and delete the unreachable opossum branch or document why it exists.

### IN-02: Unused `import os` in test_species.py

**File:** `C:/AnimalDetectorRoot/MonitorAppweb/tests/test_species.py:11`
**Issue:** `os` is imported but never referenced (verified: no `os.` usage in the file); the tests use `tempfile`, `sys`, `pathlib`, `pytest`, and a local `shutil` import.
**Fix:** Remove the `import os` line.

### IN-03: Misleading fixture comment — "JPEG header bytes (>=200 bytes)" but data is 104 bytes

**File:** `C:/AnimalDetectorRoot/MonitorAppweb/tests/test_species.py:46-47` (data repeated at 197, 246)
**Issue:** `jpeg_data = b"\xff\xd8\xff\xe0" + b"\x00" * 100` is 104 bytes, not ">=200". Harmless for `/api/events` (which never reads file contents — filenames only), but the comment misstates what the fixture guarantees and could mislead a future test that *does* depend on size (e.g. `MIN_JPEG_SIZE` checks).
**Fix:** Correct the comment to "104 bytes: JPEG SOI marker + padding" or actually pad to >=200 bytes.

### IN-04: Three tests create temp dirs inline and clean up only after assertions — leak on failure; fixture pattern duplicated

**File:** `C:/AnimalDetectorRoot/MonitorAppweb/tests/test_species.py:163-181, 193-231, 242-286`
**Issue:** `test_empty_events_dir_returns_empty_list`, `test_named_events_never_merge`, and `test_marker_labels_preserved` each call `tempfile.mkdtemp` inline and run `shutil.rmtree` *after* the asserts. Any assertion failure skips cleanup and leaks the temp directory (on Windows, a leaked dir with a lingering handle also blocks later deletion). The existing `tmp_events_dir` fixture already demonstrates the correct yield-based teardown; these three instead duplicate the setup boilerplate.
**Fix:** Refactor to a factory fixture with guaranteed teardown:
```python
@pytest.fixture()
def make_events_dir(monkeypatch):
    from MonitorApp import config as cfg
    created = []
    def _make(names):
        td = tempfile.mkdtemp(prefix="monitorapp_events_")
        for n in names:
            (Path(td) / n).write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 100)
        monkeypatch.setattr(cfg, "EVENTS_DIR", td)
        created.append(td)
        return td
    yield _make
    for d in created:
        shutil.rmtree(d, ignore_errors=True)
```

### IN-05: Missing trailing newline at end of three new files

**File:** `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/species.py:63`; `C:/AnimalDetectorRoot/MonitorAppweb/tests/test_species.py:286`; `C:/AnimalDetectorRoot/compactor/README.md:79`
**Issue:** The diff shows `\ No newline at end of file` for all three files added by this phase. POSIX text-file convention; some tools (diff, linters, `cat` concatenation) flag or mishandle them.
**Fix:** Append a trailing newline to each file.

### IN-06: Coverage gaps — empty-species fallback edge and arm-entry handling untested

**File:** `C:/AnimalDetectorRoot/MonitorAppweb/tests/test_species.py` (whole file)
**Issue:** Two behaviors that the templates explicitly code for have no test: (1) a label whose species prefix strips to empty (e.g. `" cat (x)"` with a leading space, which the filename regex can produce since `\s` consumes only one space) yields `species == ""` — the only case where the JS `entry.species || entry.animal` fallback actually engages; the server-side result (`""`) is undocumented and untested. (2) No test asserts how `/api/events` arm-action entries interact with the species field (they omit it; both templates' fallbacks must keep working). The unit tests also don't cover `None` input, though the guard handles it.
**Fix:** Add a unit test pinning the empty-prefix result (`extract_species(" cat (x)") == ""`) and an API test asserting cluster entries all carry `species` while arm entries do not (or that `species` is absent/None for them), so the JS fallback contract stays pinned.

### IN-07: Redundant walrus recomputation shadows module constant in `opossum_photo()` (pre-existing)

**File:** `C:/AnimalDetectorRoot/MonitorAppweb/MonitorApp/app.py:286`
**Issue:** `if not (OPOSSUM_PHOTO_PATH := Path(__file__).parent.parent / "opossum.jpg").exists():` re-derives and re-binds (as a function-local) the module-level `OPOSSUM_PHOTO_PATH` defined at line 272, on every request. The sibling route `opossum_icon()` (line 278) correctly uses the module constant. Not a bug today (same value), but the shadowing invites drift if the path ever changes in one place.
**Fix:** `if not OPOSSUM_PHOTO_PATH.exists():` — use the module constant like the sibling route. (Note: the walrus is also unnecessary since `send_file` on line 288 could reference the constant directly.)

### IN-08: MonitorAppweb test suite is red — 5 pre-existing stale failures erode regression signal (out-of-phase-scope files)

**File:** `C:/AnimalDetectorRoot/MonitorAppweb/tests/test_app.py:73-78`; `C:/AnimalDetectorRoot/MonitorAppweb/tests/test_events.py:170-187, 250-257, 262-270`
**Issue:** `python -m pytest tests/` yields 51 passed / 5 failed. The 5 failures assert strings for features removed before diff_base (`Feeder Dashboard` title, `#event-detail` panel, `showEventDetail`, `scrollY`/`scrollTo` preservation, `filterAnimal`/`filterType` state) — verified identically absent at diff_base and HEAD, so Phase 3 did not cause them, and the phase's own 13 tests pass. However, the phase commit message claims a "full D-03 regression suite", and a permanently-red suite cannot signal *new* regressions: the next contributor cannot distinguish fresh breakage from this stale backlog. These are test-reliability issues, reportable under the review rules despite living outside the 6 scoped files.
**Fix:** Update the 5 stale tests to assert current template content (e.g. `"Silver Dome Kibble Defender"`, `"savedScrollLeft"`, `"pollEvents"`) or delete assertions for features that no longer exist, restoring a green baseline before Phase 4 work lands.

---

_Reviewed: 2026-12-18T04:55:14Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
_Necessity rubric consulted (`~/.claude/gsd-core/references/necessity-review.md`); 0 necessity findings — the only candidate (species.py:59 `startswith('(')` guard) is excluded by the rubric's trust-boundary rule since `events/` is written by other processes (detector, compactor, users)._