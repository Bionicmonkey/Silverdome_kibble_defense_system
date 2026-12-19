#!/usr/bin/env bash
# ============================================================================
# run-compactor.sh - thin launcher for the compactor (Ubuntu/Linux)
#
# compactor.json is the SINGLE source of configuration: events_dir, cull
# curve, Ollama endpoint/model, prompt file, audit log - all set there.
# This script only hands control to the CLI. Edit the JSON, not this file.
#
# Usage:
#   chmod +x run-compactor.sh          (first run - execute bit lost crossing
#   ./run-compactor.sh                 Windows to Linux; or: bash run-compactor.sh)
#
#   ./run-compactor.sh                 dry-run (default; reports what it WOULD do)
#   ./run-compactor.sh --apply         cull/rename for real (opt-in, SAFE-01)
#   ./run-compactor.sh --help          all CLI flags (--config, --events-dir, ...)
#
# One-time setup on a fresh deploy (needs network):
#   python3 -m venv .venv
#   .venv/bin/python -m pip install -e MonitorAppweb -e .
#
# Note: the old version regenerated a .run-config.json per run to work around
# a CLI validation-order quirk (config events_dir validated before the
# --events-dir override). With events_dir set correctly in compactor.json and
# no --events-dir passed here, that workaround is obsolete - do not restore it.
# ============================================================================
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

if [ ! -x .venv/bin/python ]; then
    echo "ERROR: .venv not found. One-time bootstrap (see header above):" >&2
    echo "  python3 -m venv .venv" >&2
    echo "  .venv/bin/python -m pip install -e MonitorAppweb -e ." >&2
    exit 1
fi

exec .venv/bin/python -m compactor --config compactor.json "$@"
