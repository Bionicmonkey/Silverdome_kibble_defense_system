# The Compactor

## Overview

The compactor is a periodic CLI batch transformer for the `events/` folder produced by newdetector. It culls redundant images from multi-image events using a distance-based keep-rate curve, and identifies individual cats by name via a local LLM (qwencritter25), renaming event images so the animal's name becomes part of the event series. This README documents the prompt-development workflow for iterating on the identification prompt before naming goes live.

## Prompt development

### The return contract (what the application expects)

The identification prompt must require the model to return **ONLY the cat's name** — one or more words, spaces allowed and preserved — or `NoName` when no cat is visible. The ENTIRE response text is the vote; there is no name-extraction parsing. A chatty answer like "The cat is Mr Whiskers." becomes the name verbatim (after sanitization).

**Vote mechanics** (identify.py `majority_vote`, lines 87-119):
- Threshold = `(probes_sent // 2) + 1` — 2-of-3 for three probes, unanimity for one or two (D-13 scaling).
- Comparison is casefold + whitespace-collapse + trim, so casing and stray whitespace do NOT split votes; different wordings DO split the vote and fall to UnNamed.
- The recorded name keeps the FIRST CHRONOLOGICAL response's casing (D-10).
- `NoName` (casefolded) maps to UnNamed via `NO_NAME_SENTINELS` (identify.py lines 44-50); empty-after-sanitize is an invalid vote; threshold-not-met yields UnNamed.

**Sanitization limits** the prompt must respect (naming.py `sanitize_name`, lines 32-64):
- Strips `<>:"/\|*?` and control characters 0x00-0x1F.
- Strips INNER PARENTHESES (IDEM-01 marker unambiguity — so the prompt must never ask for parenthesized output).
- Collapses whitespace runs to a single space; trims trailing dots and spaces.
- Truncates at `MAX_NAME_LENGTH` (64). Spaces are legal and preserved (no hyphenation — deliberate deviation from the C# analog, D-10 fidelity).

The shipped `identify_prompt.txt` is the ternary test classifier (orange to PUMPKIN, gray to FLUFFY, none to NoName). The contract applies to any prompt the user swaps in; the real cat-name roster prompt is a v2 item (OPS-04), out of scope here.

### Running the prompt against a test set (TEST-02)

The verified invocation, exe path verbatim:

```bash
"C:\AnimalDetectorRoot\quickvalidator\ollama-batcher\bin\Debug\net10.0\ollama-batcher.exe" --folder <small test folder> --prompt "<paste the full contents of identify_prompt.txt>" --model qwencritter25
```

**Flags** (Program.cs lines 137-142):
- `--folder` (required): path to folder containing JPG images.
- `--prompt` (required): INLINE TEXT ONLY — there is no prompt-file flag; the tool is used as-is per D-04.
- `--model` (default `qwencritter25`): Ollama model name.

**Endpoint**: the batcher hardcodes `http://127.0.0.1:11434/api/chat` (Program.cs line 279) — it expects a LOCAL Ollama and offers no endpoint option. The compactor's own config endpoint default (`http://192.168.1.186:11434`) is a separate surface and must not be conflated with the batcher.

**Results** land in `C:\code\quickvalidator\results\<runNumber>\` (Program.cs lines 51-52): one .txt per image plus a consolidated `results.txt` (one line per image: basename, response, seconds; then totals). On this machine that root is real and existing; the repo's `quickvalidator*.bat` wrappers point at the same `C:\code` tree with stale sub-paths — a known wart, mentioned briefly, NOT fixed (D-04).

**Failure modes**:
- An empty folder exits 1 printing `No JPG files found in: <path>` (lines 44-48).
- A per-image model error is caught, printed as FAILED, and the run still completes with exit 0 (lines 74-78) — so check the results, not just the exit code.
- The first call includes model load (~20s measured warm at plan time; allow several minutes cold).

### Wiring identify_prompt.txt to both consumers (TEST-01)

The standalone-file mapping that closes TEST-01: the compactor reads `identify_prompt.txt` via the config key `prompt_file` (default `identify_prompt.txt`; a relative value resolves against the CONFIG FILE's directory, not the cwd — config.py lines 161-174, identify.py `load_prompt_text` lines 281-298), and the batcher consumes the same file's contents pasted into `--prompt`.

One file, byte-identical input to both consumers; editing it changes both.

**Loader failure modes**:
- Missing file raises ConfigError "prompt file not found".
- Empty or whitespace-only raises ConfigError "prompt file is empty".
- The compactor reads the prompt file as UTF-8.

### Assembling a test folder

**Source**: Copy a small subset from the test folder `C:\AnimalDetectorRoot\events` (refresh source `E:\events` per the Phase 1 D-04 topology) — a suggested 10-30 images spanning a few cat events is enough to iterate a prompt.

**Workflow is COPY-ONLY**: never move, rename, or delete anything in the source events folder. The batcher opens input images read-only and writes only to its results dir (Program.cs); the README states this explicitly so prompt development can never damage the source data.

**Run batcher invocations SEQUENTIALLY**: the run-number is derived from the results root with no locking (Program.cs lines 221-225), so two concurrent runs can pick the same run number and interleave results.

### Edge cases and known warts

**Empty or whitespace-only prompt file**: the compactor raises ConfigError "prompt file is empty" (exit 1 per the CLI contract); a missing prompt file raises "prompt file not found". The compactor reads the prompt file as UTF-8.

**Vote-boundary semantics**: exactly `threshold` ((probes_sent // 2) + 1) matching responses win; a 1-1-1 split or any sub-threshold outcome yields UnNamed; casing and stray whitespace never split a vote, different wordings always can.

**The `(UnNamed)` vs `(No Name)` distinction** (Phase 2 D-11): `(UnNamed)` marks a CAT whose identification failed; `(No Name)` marks a species that was never named (opossum and other non-cat events). The two strings stay distinct in filenames and docs.

**Known warts** (brief, per CONTEXT discretion — mentioned, NOT fixed, D-04):
- The batcher writes results outside the repo to `C:\code\quickvalidator\results\<runNumber>`.
- The repo's `quickvalidator*.bat` wrappers reference stale `C:\code\quickvalidator` sub-paths.
- First-call latency includes model load (~20s warm, several minutes cold).