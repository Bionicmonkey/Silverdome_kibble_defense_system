# Phase 3: Web Compatibility & Prompt Testing - Context

**Gathered:** 2026-12-17
**Status:** Ready for planning

<domain>
## Phase Boundary

MonitorAppweb displays renamed `<species> (<name>)` events correctly alongside the legacy `<species>` format, AND the user can validate/develop the identification prompt against test event images using the existing quickvalidator/ollama-batcher tooling with a documented application return-contract.

Requirements in scope: WEB-01, WEB-02, TEST-01, TEST-02.

Out of scope for this phase: renaming-format changes (IDENT-04 contract is locked), grouping-algorithm changes (Phase 1/2 locked), the real cat-name roster prompt (OPS-04, v2), opossum naming (out of scope), rename-target collision F1 (see Deferred), live-data conflict handling (OPS-02, v2).

**Key scoping insight from scouting:** the timeline template already renders the full label (`entry.animal.toUpperCase()` at timeline.html:604), and `normalize_animal_label` preserves parentheses — so WEB-02's "display the full label" is already satisfied by the existing pipeline. The real gap is icon/highlight matching: `getAnimalIcon()` matches on the animal string, so `cat (mrwhiskers)` falls through to the generic icon. This phase is a **minimal additive fix**, not a display rewrite.

</domain>

<decisions>
## Implementation Decisions

### Web display compatibility (WEB-01/WEB-02)
- **D-01:** **Minimal additive change to MonitorAppweb — leave the capability alone if grouping and displaying stay unhurt.** User verbatim: *"if the logic for grouping and displaying is unhurt by the changes then leave this capability alone - however we have to be sure that finding the right icon (cat vs opossum) and display behaviours work to show both species and name correctly."* Concretely: grouping logic (`grouping.py`) is NOT touched (Phase 2 D-09 locked: named events are their own clusters via strict label equality); full-label display stays exactly as-is; icon/highlight matching must resolve the species from the label prefix before the parenthesis so `cat (whiskers)` gets the cat icon and both species and name display correctly. — **Reversibility:** reversible — additive display-layer change, no contract or grouping semantics touched.
- **D-02:** **Species extraction is a server-side pure Python helper, not client-side JS parsing.** Put the label→species parse (prefix before `(`, casefold-tolerant) in a small pure function server-side (near `grouping.py` or a new module), expose it to the templates (e.g. an added field in the `/api/events` JSON), and let the timeline/dashboard JS consume it. Rationale: the user chose automated proof over manual inspection, and both templates currently duplicate `getAnimalIcon()` — a single server-side source of truth fixes both. — **Reversibility:** reversible — new pure function + additive API field; legacy field unchanged.
- **D-03:** **Verification = pytest regression alongside the existing grouping tests.** Automated proof that (a) grouping parity is unhurt on the real test folder, (b) legacy `<species>` labels behave exactly as before (WEB-01 additive guarantee), (c) renamed `<species> (<name>)` labels parse to the right species, and (d) the `No Name`/`(UnNamed)` markers survive normalization. Mirrors `MonitorAppweb/tests/test_events.py` conventions (tempfile synthetic events dir, monkeypatch config). Manual browser check is optional garnish, not the proof. — **Reversibility:** reversible — tests only.

### Prompt-testing workflow (TEST-01/TEST-02)
- **D-04:** **No new harness code — quickvalidator/ollama-batcher is used AS-IS.** User verbatim: *"based on the totality of the plans i think the quick validator will work as it is to allow me to develop the name identification prompt. i just need to know the application expectations of the return such as 'return just one word containing the name'."* The Phase 3 deliverable for TEST-02 is therefore the **documented application return-contract + how-to-run instructions**, not a runner script and not a C# change. Do NOT add `--prompt-file` to ollama-batcher and do NOT build a compactor test mode. — **Reversibility:** reversible — if the doc-only approach proves insufficient during real prompt development, a harness can be added later without undoing anything.
- **D-05:** **The response contract: name only, spaces allowed.** The prompt being developed must require the model to return ONLY the cat's name (one or more words, e.g. `Mr Whiskers`) — no sentences, no punctuation around it — and `NoName` when no cat is visible. This is grounded in the ACTUAL Phase 2 pipeline behavior (researcher/planner must keep the doc faithful to this code, not to intuition):
  - The ENTIRE response text is the vote — there is no name-extraction parsing (`identify.py::majority_vote` sanitizes and votes on the whole string). A chatty answer like "The cat is Mr Whiskers." becomes the name verbatim (sanitized).
  - Vote threshold: `(probes_sent // 2) + 1` — 2-of-3 for three probes; comparison is casefold + whitespace-collapse + trim, so casing and stray whitespace do NOT split votes — but different wordings (`Mr Whiskers` vs `Whiskers`) DO split votes → `UnNamed`. Prompt consistency is the user's lever.
  - `NoName` (casefolded) maps to `UnNamed` via `NO_NAME_SENTINELS` (pitfall 8); empty-after-sanitize is an invalid vote; threshold-not-met → `UnNamed`.
  - `sanitize_name` limits the prompt must respect: strips `<>:"/\|*?` + control chars, strips INNER PARENTHESES (marker unambiguity, IDEM-01), collapses whitespace runs, trims trailing dots/spaces, truncates at 64 chars (`MAX_NAME_LENGTH`). Spaces are legal and preserved (no hyphenation — deliberate deviation from the C# analog, D-10 fidelity).
  - Response content may arrive as a string OR an array of `{text}` parts (both handled, D-07); `think=False`; one `chat()` call per probe image.
  - **Reversibility:** reversible — the contract is documentation of existing code; changing it later means editing the doc (and possibly `NO_NAME_SENTINELS` if a different sentinel is chosen, which IS a code change).
- **D-06:** **Doc home: a "Prompt development" section in a new `compactor/README.md`.** Contents: the D-05 return contract; how to assemble a small test folder from `C:\AnimalDetectorRoot\events` (refresh source `E:\events`); and the exact ollama-batcher invocation with CORRECT paths — the existing `quickvalidator*.bat` files point at stale `C:\code\quickvalidator\...` paths, and the README gives the working invocation WITHOUT modifying the C# tool or the .bat files. This section is also what closes TEST-01: `compactor/identify_prompt.txt` already exists as the standalone prompt file (Phase 2 D-08), and the README shows how to feed it to both the compactor (via config `prompt_file`) and ollama-batcher (via `--prompt` inline text) unchanged. — **Reversibility:** reversible — documentation.

### Claude's Discretion
Not user decisions — planner/researcher latitude within the constraints above:
- Exact home/name of the species helper (extend `grouping.py` vs new module) and the API exposure shape (added `species` field vs separate endpoint) — additive either way.
- How the highlight logic (`.animal-event.highlight`) treats parenthetical labels — resolve via the same species helper; keep legacy behavior for labels without parentheses.
- README structure/wording, and how many/how large a test folder the doc suggests (guidance only — the user assembles it by hand).
- Whether the doc mentions the stale `.bat` paths as a known wart (yes, briefly) vs ignoring them.
- TEST-01 satisfaction evidence: the planner should map identify_prompt.txt + README section to TEST-01 explicitly in the plan's requirements coverage.

### Carried forward (locked in prior phases — do not re-litigate)
- Phase 2 D-09: named events are their own timeline clusters; grouping chains on strict label equality; NEVER strip the parenthetical in grouping (costly to reverse).
- Phase 2 D-10: LLM name casing preserved in filenames; web display must tolerate any casing.
- Phase 2 D-11: `(UnNamed)` (cat failed identification) and `(No Name)` (species never named) stay distinct.
- Phase 1 D-05: MonitorAppweb `config.py` EVENTS_DIR aligned to `C:\AnimalDetectorRoot\events` (test folder).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase & requirements
- `.planning/ROADMAP.md` — Phase 3 goal, 3 success criteria, requirement mapping (WEB/TEST)
- `.planning/REQUIREMENTS.md` — WEB-01, WEB-02, TEST-01, TEST-02 definitions; traceability table
- `.planning/PROJECT.md` — core value, real-data statistics (6,183 images; 92 multi-image events)

### Prior phase context
- `.planning/phases/01-foundation-grouping-seam/01-CONTEXT.md` — D-01..D-10 (grouping seam, editable install, events-dir topology)
- `.planning/phases/02-atomic-event-pipeline/02-CONTEXT.md` — D-09..D-11 (named-event cluster semantics, casing, UnNamed/No Name distinction), D-08 (prompt file)

### MonitorAppweb (the display target — sibling project at `../MonitorAppweb`)
- `../MonitorAppweb/MonitorApp/grouping.py` — `normalize_animal_label` (preserves parentheses; strips only known variant suffixes), `group_events`, `EVENT_GAP_SECONDS`, `EVENT_FILENAME_RE`. NOT to be modified except additively if the species helper lands here (D-02).
- `../MonitorAppweb/MonitorApp/app.py` — `/api/events` endpoint (~L288): builds cluster entries with `animal` = normalized label; the place the species helper gets exposed.
- `../MonitorAppweb/MonitorApp/templates/timeline.html` — `entry.animal.toUpperCase()` full-label render (L604), `getAnimalIcon()` (L509), opossum/raccoon/ferret regex matching (L592-599), highlight class logic.
- `../MonitorAppweb/MonitorApp/templates/dashboard.html` — duplicated `getAnimalIcon()` (L360), last-animal render (L289).
- `../MonitorAppweb/tests/test_events.py` — pytest fixture conventions to mirror for the D-03 regression tests.

### Compactor (the contract source)
- `compactor/identify_prompt.txt` — the standalone identification prompt file (currently the ternary PUMPKIN/FLUFFY/NoName test prompt; TEST-01 artifact).
- `compactor/compactor/identify.py` — `majority_vote`, `NO_NAME_SENTINELS`, `select_probes`, `identify_event`, `load_prompt_text` — the exact pipeline behavior the README contract must document (D-05).
- `compactor/compactor/naming.py` — `sanitize_name` + `MAX_NAME_LENGTH = 64` — the sanitization limits the prompt must respect.
- `compactor/compactor/config.py` — `prompt_file` resolution (relative → config file's directory).

### Prompt-testing tooling (used as-is — NOT modified)
- `quickvalidator/ollama-batcher/Program.cs` — CLI contract: `--folder <path> --prompt "text" --model <name>`; prompt is inline text only; results written to a results dir.
- `quickvalidator/quickvalidator.bat` (+ numbered variants) — existing wrappers with prompts embedded inline; point at STALE `C:\code\quickvalidator\...` paths (README documents the correct invocation instead).

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `MonitorApp/grouping.py::normalize_animal_label` — already parenthesis-preserving; the species helper parses its OUTPUT (label prefix before `(`), never modifies it.
- `/api/events` JSON — single choke point both templates consume; adding a `species` field is additive and fixes both templates at once.
- `compactor/identify.py` + `compactor/naming.py` — the response contract already exists IN CODE; Phase 3 documents it, it does not invent it.
- `compactor/identify_prompt.txt` — TEST-01's standalone file already shipped in Phase 2.
- `quickvalidator/ollama-batcher.exe` — works as-is for TEST-02 (D-04).

### Established Patterns
- pytest with tempfile synthetic events dirs + monkeypatch config (MonitorAppweb `tests/test_events.py`; compactor `tests/`).
- Additive-only changes to MonitorAppweb (WEB-01: "existing behavior preserved").
- Jinja templates + vanilla JS fetching `/api/events`; no JS build step or JS test harness exists — a reason D-02 puts parsing server-side.

### Integration Points
- MonitorAppweb imports: compactor already imports `MonitorApp.grouping` via editable install — but Phase 3's web changes live INSIDE MonitorAppweb, not the compactor.
- The compactor's rename output (`<datetime> <species> (<name>).jpg`, 2,528 marked files already on disk per STATE.md) is what the web app must now display correctly.
- Ollama endpoint `http://192.168.1.186:11434`, model `qwencritter25` — the batcher invocations in the README should use these.

</code_context>

<specifics>
## Specific Ideas

- User's contract intuition (verbatim): *"i just need to know the application expectations of the return such as 'return just one word containing the name'"* — refined by D-05 to "name only, spaces allowed" after reviewing that sanitize_name preserves spaces and majority_vote casefolds.
- User's web-scope constraint (verbatim): *"if the logic for grouping and displaying is unhurt by the changes then leave this capability alone - however we have to be sure that finding the right icon (cat vs opossum) and display behaviours work to show both species and name correctly."*
- Test-folder source for prompt development: `C:\AnimalDetectorRoot\events` (6,183 files; refresh from `E:\events`); the user assembles a small subset by hand — no automated curation in v1.

</specifics>

<deferred>
## Deferred Ideas

- **Rename-target collision F1** — 239 files lost when opossum/opossum_consensus duplicate datetime prefixes normalize to the same rename target (`Path.replace` overwrite). Recorded-not-fixed at Phase 2 close; fixing it would change the IDENT-04 rename-format contract. STATE.md flags it as needing a "Phase 3+ decision"; the user did not pull it into this phase's scope. Future phase or explicit v2 item.
- **Real cat-name roster prompt** (OPS-04, v2) — Phase 3 establishes the workflow + contract; the roster prompt itself is v2.
- Carried-forward v2 items remain tracked in REQUIREMENTS.md: OPS-01 Task Scheduler auto-registration, OPS-02 live-data conflict handling, OPS-03 quarantine mode, OPS-05 opossum naming, SAFE-03 lock file.

None of the discussion introduced scope creep beyond these noted items.

</deferred>

---

*Phase: 3-Web Compatibility & Prompt Testing*
*Context gathered: 2026-12-17*