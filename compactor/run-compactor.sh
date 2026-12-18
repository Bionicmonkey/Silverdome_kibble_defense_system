#!/usr/bin/env bash
# ============================================================================
# run-compactor.sh - Ubuntu launcher for the compactor
#
# Expected layout (as deployed):
#   ~/Downloads/AnimalDetector/Compactor/   <- this script (the deploy folder)
#   ~/Downloads/AnimalDetector/Events/      <- the events folder (sibling)
#
# Usage:
#   chmod +x run-compactor.sh    (first run - the execute bit is lost crossing
#   ./run-compactor.sh           Windows to Linux; or just: bash run-compactor.sh)
#
#   EVENTS_DIR=/some/path ./run-compactor.sh   - override the events folder
#
# Safety:
#   * DRY-RUN is the default - the compactor reports what it WOULD do.
#   * --apply is opt-in (SAFE-01): "./run-compactor.sh --apply" actually
#     culls/renames. Any extra arguments are passed through to the CLI.
#   * The first run bootstraps a Python venv and pip-installs the bundled
#     source as editable installs - it needs network access.
# ============================================================================
set -euo pipefail

# --- (1) App directory: works from any cwd -----------------------------------
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# --- (2) Events directory: sibling-of-script default, env override ------------
EVENTS_DIR="${EVENTS_DIR:-$APP_DIR/../Events}"
if [ ! -d "$EVENTS_DIR" ]; then
    echo "ERROR: Events directory not found: $EVENTS_DIR" >&2
    echo "Hint: set EVENTS_DIR=/path/to/events (env override), or place an" >&2
    echo "      'Events' folder next to this script's directory." >&2
    exit 1
fi
# Canonicalize to an absolute path in a subshell - the script's cwd is untouched.
EVENTS_DIR="$(cd "$EVENTS_DIR" && pwd)"

# --- (3) python3 + version check (>= 3.11) ------------------------------------
if ! command -v python3 >/dev/null 2>&1; then
    echo "ERROR: python3 not found on PATH." >&2
    echo "Hint: sudo apt install python3 python3-venv" >&2
    exit 1
fi
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
    echo "ERROR: Python >= 3.11 required; found: $(python3 --version 2>&1)" >&2
    echo "Hint (Ubuntu 22.04): add the deadsnakes PPA, then install" >&2
    echo "      python3.11 and python3.11-venv." >&2
    exit 1
fi

# --- (4) Locate the MonitorAppweb source ---------------------------------------
# The deploy bundles ./MonitorAppweb; ../MonitorAppweb and /opt/MonitorAppweb
# are fallbacks. A candidate qualifies only with BOTH pyproject.toml AND a
# MonitorApp/ subdirectory.
MON_DIR=""
for cand in "$APP_DIR/MonitorAppweb" "$APP_DIR/../MonitorAppweb" /opt/MonitorAppweb; do
    if [ -f "$cand/pyproject.toml" ] && [ -d "$cand/MonitorApp" ]; then
        MON_DIR="$cand"
        break
    fi
done
if [ -z "$MON_DIR" ]; then
    echo "ERROR: MonitorAppweb source not found (need pyproject.toml + MonitorApp/)." >&2
    echo "Looked in: ./MonitorAppweb, ../MonitorAppweb, /opt/MonitorAppweb" >&2
    echo "The deploy bundles ./MonitorAppweb - this fires only if it was removed." >&2
    exit 1
fi

# --- (5) Venv bootstrap (self-healing) ------------------------------------------
# Needed when .venv/bin/python is missing OR when the editable installs no
# longer resolve (e.g. the folder was moved, breaking the .pth files).
VENV_PY="$APP_DIR/.venv/bin/python"
if [ ! -x "$VENV_PY" ] || ! "$VENV_PY" -c 'import compactor, MonitorApp' >/dev/null 2>&1; then
    echo "[run-compactor] Bootstrapping venv at $APP_DIR/.venv ..."
    if ! python3 -m venv "$APP_DIR/.venv"; then
        PYMIN="$(python3 -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')"
        echo "ERROR: 'python3 -m venv' failed." >&2
        echo "Hint: sudo apt install python3${PYMIN}-venv   (python3 --version: $(python3 --version 2>&1))" >&2
        exit 1
    fi
    # Editable installs mirror the project's documented canonical install and
    # make code updates on the server take effect without reinstalling.
    "$VENV_PY" -m pip install -e "$MON_DIR"
    "$VENV_PY" -m pip install -e "$APP_DIR"
fi

# --- (6) Generate the runtime config --------------------------------------------
# WHY this exists (required workaround - do not "simplify" it away):
#   cli.py calls load_config(), which validates the CONFIG FILE's events_dir
#   BEFORE applying the --events-dir CLI override. The shipped compactor.json
#   carries a Windows path that fails validation on Linux (exit 1) even when
#   --events-dir is passed. So .run-config.json is regenerated on EVERY run:
#   the deployed compactor.json with ONLY the events_dir key replaced by the
#   resolved absolute events dir. prompt_file and audit_log stay RELATIVE -
#   config.py resolves them against the config file's parent directory
#   (APP_DIR), so they land correctly there.
# EDIT compactor.json, NOT this generated file - it is overwritten every run.
"$VENV_PY" - "$APP_DIR" "$EVENTS_DIR" <<'PYEOF'
import json
import sys
from pathlib import Path

app_dir = Path(sys.argv[1])
events_dir = sys.argv[2]

cfg = json.loads((app_dir / "compactor.json").read_text(encoding="utf-8"))
cfg["events_dir"] = events_dir
# prompt_file / audit_log intentionally untouched (stay relative -> APP_DIR).

out = app_dir / ".run-config.json"
out.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
PYEOF

# --- (7) Run ----------------------------------------------------------------------
MODE="dry-run (SAFE-01: pass --apply to cull/rename for real)"
case " $* " in
    *" --apply "*) MODE="APPLY - destructive cull/rename ENABLED" ;;
esac

echo "[run-compactor] APP_DIR:    $APP_DIR"
echo "[run-compactor] EVENTS_DIR: $EVENTS_DIR"
echo "[run-compactor] Mode:       $MODE"

exec "$APP_DIR/.venv/bin/python" -m compactor \
    --config "$APP_DIR/.run-config.json" \
    --events-dir "$EVENTS_DIR" \
    "$@"
