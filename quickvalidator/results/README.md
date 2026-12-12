# Historical Validation Results — DO NOT REWRITE

The files in this directory (`quickvalidator/results/`) are **historical recorded validation runs** of the `ollama-batcher` tool. They are preserved as-is for reference.

## Important: the model used for these runs is retired

- These runs were produced with the Ollama model **`qwen3.5:4b`**, which is **NO LONGER USED**.
- The current default model is **`qwencritter25`** (Ollama API name). Its underlying GGUF model file is **`qwen25vl_critter`** (a.k.a. Qwen25Vl_Critter).

## Do not modify

These result files are intentionally preserved **UNCHANGED** as a historical record. They must **NOT** be rewritten, regenerated, or "corrected" to reference the current model name. The `qwen3.5:4b` references inside them are accurate historical facts about when the runs were produced.

If you need fresh validation results, run the current `ollama-batcher` (which now defaults to `qwencritter25`) against a new output directory rather than editing these files.
