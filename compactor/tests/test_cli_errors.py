"""CLI error-contract tests (Plan 01-03 Task 4).

Expected failures NEVER produce a Python traceback:
  - missing config path      -> exit 1, stderr "compactor: config error: ..."
  - malformed JSON config    -> exit 1, clean message
  - nonexistent events_dir   -> exit 1, message names the path
  - usage error (bad flag)   -> exit 1, clean message (contract: 0/1/2)
  - valid run                -> exit 0

The CLI is invoked as a real subprocess so the assertions cover the actual
process exit code and the real stderr stream — not an in-process shortcut.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

# Same bootstrap convention as test_seam.py / test_parity.py.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))


def _run_cli(args):
    """Run the CLI as a subprocess; return the CompletedProcess."""
    env = os.environ.copy()
    # Hermetic: the subprocess must import the WORKTREE's MonitorAppweb (the
    # code under development), not the editable install's copy.
    env["PYTHONPATH"] = str(_MONITORAPPWEB) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-m", "compactor", *args],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        encoding="utf-8",
        timeout=120,
    )


def _valid_config_dict(events_dir):
    return {
        "events_dir": str(events_dir),
        "settling_threshold_seconds": None,
        "cull_curve": [
            {"max_distance_seconds": 60, "keep_every": 1},
            {"max_distance_seconds": None, "keep_every": 10},
        ],
        "probe_count": 3,
        "ollama": {
            "endpoint": "http://127.0.0.1:11434",
            "model": "qwencritter25",
            "timeout_seconds": 120,
            "keep_alive": "5m",
            "num_ctx": None,
        },
    }


class TestCliErrorContract:
    """Exit codes: 0 success, 1 config/usage, 2 unexpected — no tracebacks."""

    def test_missing_config_path_exits_1_cleanly(self, tmp_path):
        proc = _run_cli(["--config", str(tmp_path / "nonexistent.json")])
        assert proc.returncode == 1, f"stderr: {proc.stderr}"
        assert "config error" in proc.stderr
        assert "Traceback" not in proc.stderr
        assert "Traceback" not in proc.stdout

    def test_malformed_json_config_exits_1_cleanly(self, tmp_path):
        bad = tmp_path / "bad.json"
        bad.write_text("{not valid json", encoding="utf-8")
        proc = _run_cli(["--config", str(bad)])
        assert proc.returncode == 1, f"stderr: {proc.stderr}"
        assert "config error" in proc.stderr
        assert "Traceback" not in proc.stderr
        assert "Traceback" not in proc.stdout

    def test_nonbinary_garbage_config_exits_1_cleanly(self, tmp_path):
        """Hardening: a binary (non-UTF8) config file fails as ConfigError,
        never a raw UnicodeDecodeError traceback."""
        bad = tmp_path / "binary.json"
        bad.write_bytes(b"\xff\xfe\x00\x80\x01\x02 not utf-8 at all")
        proc = _run_cli(["--config", str(bad)])
        assert proc.returncode == 1, f"stderr: {proc.stderr}"
        assert "config error" in proc.stderr
        assert "Traceback" not in proc.stderr

    def test_nonexistent_events_dir_exits_1_names_path(self, tmp_path):
        missing = tmp_path / "no_such_events_dir"
        cfg_path = tmp_path / "compactor.json"
        cfg_path.write_text(
            json.dumps(_valid_config_dict(missing)), encoding="utf-8"
        )
        proc = _run_cli(["--config", str(cfg_path)])
        assert proc.returncode == 1, f"stderr: {proc.stderr}"
        assert "config error" in proc.stderr
        # The message names the offending path.
        assert "no_such_events_dir" in proc.stderr
        assert "Traceback" not in proc.stderr

    def test_usage_error_exits_1_cleanly(self):
        """Contract: usage errors exit 1 (not argparse's default 2)."""
        proc = _run_cli(["--bogus-flag"])
        assert proc.returncode == 1, f"stderr: {proc.stderr}"
        assert "usage error" in proc.stderr
        assert "Traceback" not in proc.stderr

    def test_valid_run_exits_0(self, tmp_path):
        events_dir = tmp_path / "events"
        events_dir.mkdir()
        cfg_path = tmp_path / "compactor.json"
        cfg_path.write_text(
            json.dumps(_valid_config_dict(events_dir)), encoding="utf-8"
        )
        proc = _run_cli(["--config", str(cfg_path)])
        assert proc.returncode == 0, f"stderr: {proc.stderr}"
        assert "DRY RUN" in proc.stdout
        assert "Totals" in proc.stdout