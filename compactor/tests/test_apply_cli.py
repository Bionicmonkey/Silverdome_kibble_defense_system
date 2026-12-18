"""Apply-path CLI contract tests (Phase 02, Plan 02-02).

The CLI is invoked as a real subprocess (the `_run_cli` shape from
test_cli_errors.py) so the assertions cover the actual process exit code and
the real filesystem mutation. A fake Ollama HTTP server (threading, ephemeral
port) stands in for the LAN model so the cat-naming path is exercised
end-to-end WITHOUT network dependence: the subprocess's real ollama client
talks to it over TCP.

Pinned contracts:
  - --apply end-to-end on a tempfile dir exits 0 and mutates the files as the
    curve projects (kept count == the pure-function projection).
  - the dry-run default still leaves the dir byte-identical (SAFE-01).
  - the --events-dir override still wins over the config file in apply mode.
  - a cat event in the burst is named and renamed (the fake server's answer);
    an opossum event is marked (No Name) with NO LLM call (request count).
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

# Same bootstrap convention as test_seam.py / test_parity.py.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))

from compactor.config import CullTier
from compactor.cull import apply_gap_cap, guarded_kept, select_kept
from compactor.grouping import EVENT_GAP_SECONDS

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 100  # valid JPEG SOI + padding

# The fake server's answer — the test prompt's orange-cat branch.
FAKE_NAME = "PUMPKIN"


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


def _valid_config_dict(events_dir, ollama_endpoint="http://127.0.0.1:11434"):
    """The test_cli_errors.py shape, extended with the three Phase 2 keys."""
    return {
        "events_dir": str(events_dir),
        "settling_threshold_seconds": None,
        "cull_curve": [
            {"max_distance_seconds": 60, "keep_every": 1},
            {"max_distance_seconds": 240, "keep_every": 4},
            {"max_distance_seconds": 480, "keep_every": 6},
            {"max_distance_seconds": None, "keep_every": 10},
        ],
        "probe_count": 3,
        "prompt_file": "identify_prompt.txt",
        "probe_margin": 3,
        "identify_retries": 3,
        "ollama": {
            "endpoint": ollama_endpoint,
            "model": "qwencritter25",
            "timeout_seconds": 120,
            "keep_alive": "5m",
            "num_ctx": None,
        },
    }


class _FakeOllamaHandler(BaseHTTPRequestHandler):
    """Answers POST /api/chat with a valid ChatResponse JSON; counts requests."""

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        self.server.requests.append(self.rfile.read(length))
        body = json.dumps(
            {
                "model": "qwencritter25",
                "created_at": "2026-12-17T00:00:00.000000Z",
                "done": True,
                "done_reason": "stop",
                "message": {"role": "assistant", "content": FAKE_NAME},
            }
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # silence the request log


@pytest.fixture()
def fake_ollama():
    """A threading fake Ollama server on an ephemeral port; yields (server, endpoint)."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _FakeOllamaHandler)
    server.requests = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    yield server, f"http://127.0.0.1:{port}"
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


@pytest.fixture()
def burst_dir():
    """The synthetic burst from test_no_modification.py: opossum x3 within the
    gap, cat x2, next-day dog x1 — plus non-event files that must survive."""
    td = tempfile.mkdtemp(prefix="compactor_apply_events_")
    event_names = [
        "20261112_04_58_46 opossum.jpg",  # t=04:58:46
        "20261112_04_59_10 opossum.jpg",  # +24s  -> same cluster
        "20261112_04_59_40 opossum.jpg",  # +30s  -> same cluster
        "20261112_06_10_00 cat.jpg",      # animal change -> new cluster
        "20261112_06_11_15 cat.jpg",      # +75s  -> same cat cluster
        "20261113_08_00_00 dog.jpg",      # next day -> own cluster
    ]
    for n in event_names:
        (Path(td) / n).write_bytes(JPEG)
    (Path(td) / "notes.txt").write_text("not an event file\n", encoding="utf-8")
    yield td
    shutil.rmtree(td, ignore_errors=True)


@pytest.fixture()
def cfg_dir(burst_dir):
    """A temp config directory holding compactor.json + the prompt file."""
    td = tempfile.mkdtemp(prefix="compactor_apply_cfg_")
    cfg_path = Path(td) / "compactor.json"
    yield td, cfg_path
    shutil.rmtree(td, ignore_errors=True)


def _write_cfg(cfg_path, events_dir, endpoint):
    cfg_path.write_text(
        json.dumps(_valid_config_dict(events_dir, ollama_endpoint=endpoint)),
        encoding="utf-8",
    )
    # The prompt file resolves relative to the config file's directory (D-08).
    (cfg_path.parent / "identify_prompt.txt").write_text(
        "Look at the cat in this picture.", encoding="utf-8"
    )


class TestApplyEndToEnd:
    """--apply mutates as the curve projects; dry-run stays byte-identical."""

    def test_apply_mutates_as_curve_projects(self, burst_dir, fake_ollama, cfg_dir):
        """48-image opossum burst: the kept count equals the pure-function
        projection (select_kept -> apply_gap_cap -> guarded_kept)."""
        server, endpoint = fake_ollama
        cfg_path = cfg_dir[1]
        _write_cfg(cfg_path, burst_dir, endpoint)

        # The projection: mirror the pipeline's pure keep-set computation.
        from datetime import datetime, timedelta

        base = datetime(2026, 11, 12, 4, 58, 46)
        timestamps = [base + timedelta(seconds=6 * i) for i in range(48)]
        curve = [CullTier(60, 1), CullTier(240, 4), CullTier(480, 6), CullTier(None, 10)]
        kept_idx = select_kept(timestamps, curve)
        kept_idx = apply_gap_cap(timestamps, kept_idx, EVENT_GAP_SECONDS)
        kept_idx = guarded_kept(timestamps, kept_idx)
        expected_kept = len(kept_idx)

        # A separate 48-image dir for the projection test (the burst fixture
        # holds the 6-file synthetic burst, not 48 images).
        big_dir = tempfile.mkdtemp(prefix="compactor_apply_big_")
        try:
            for i in range(48):
                dt = base + timedelta(seconds=6 * i)
                name = dt.strftime("%Y%m%d_%H_%M_%S") + " opossum.jpg"
                (Path(big_dir) / name).write_bytes(JPEG)
            _write_cfg(cfg_path, big_dir, endpoint)

            proc = _run_cli(["--config", str(cfg_path), "--apply"])
            assert proc.returncode == 0, f"stderr: {proc.stderr}"
            assert "APPLY" in proc.stdout

            names = [p.name for p in Path(big_dir).iterdir()]
            assert len(names) == expected_kept, (
                f"kept {len(names)} files, curve projects {expected_kept}"
            )
            assert all("(" in n for n in names), "every kept file is marked"
            # No LLM calls: opossum events are never named (IDENT-02).
            assert len(server.requests) == 0
        finally:
            shutil.rmtree(big_dir, ignore_errors=True)

    def test_dry_run_default_leaves_dir_byte_identical(self, burst_dir, fake_ollama, cfg_dir):
        """SAFE-01: the dry-run default mutates nothing — not even the fake
        server is contacted."""
        server, endpoint = fake_ollama
        cfg_path = cfg_dir[1]
        _write_cfg(cfg_path, burst_dir, endpoint)

        def _snapshot():
            return {
                p.name: (p.stat().st_size, p.stat().st_mtime_ns)
                for p in Path(burst_dir).iterdir()
                if p.is_file()
            }

        before = _snapshot()
        proc = _run_cli(["--config", str(cfg_path)])
        assert proc.returncode == 0, f"stderr: {proc.stderr}"
        assert "DRY RUN" in proc.stdout
        after = _snapshot()
        assert before == after, "dry-run must leave the dir byte-identical"
        assert len(server.requests) == 0, "dry-run makes no LLM calls"

    def test_events_dir_override_wins_in_apply_mode(self, burst_dir, fake_ollama, cfg_dir):
        """CONF-01: the --events-dir override wins over the config file value,
        in apply mode."""
        server, endpoint = fake_ollama
        cfg_path = cfg_dir[1]
        # Config points at an EMPTY decoy dir; the CLI override points at the
        # real burst dir.
        decoy = tempfile.mkdtemp(prefix="compactor_apply_decoy_")
        try:
            _write_cfg(cfg_path, decoy, endpoint)
            proc = _run_cli(
                ["--config", str(cfg_path), "--events-dir", burst_dir, "--apply"]
            )
            assert proc.returncode == 0, f"stderr: {proc.stderr}"
            assert "APPLY" in proc.stdout

            override_names = [p.name for p in Path(burst_dir).iterdir()]
            decoy_names = [p.name for p in Path(decoy).iterdir()]
            # The override dir was mutated (events marked); the decoy untouched.
            assert any("(" in n for n in override_names), "override dir mutated"
            assert decoy_names == [], "config-file dir must NOT be mutated"
        finally:
            shutil.rmtree(decoy, ignore_errors=True)


class TestCatNamingEndToEnd:
    """A cat event in the burst is named and renamed; an opossum event is
    marked (No Name) with NO LLM call."""

    def test_cat_event_named_opossum_not_called(self, burst_dir, fake_ollama, cfg_dir):
        server, endpoint = fake_ollama
        cfg_path = cfg_dir[1]
        _write_cfg(cfg_path, burst_dir, endpoint)

        proc = _run_cli(["--config", str(cfg_path), "--apply"])
        assert proc.returncode == 0, f"stderr: {proc.stderr}"
        assert "APPLY" in proc.stdout

        names = sorted(p.name for p in Path(burst_dir).iterdir())

        # The cat event (2 images) is named by the fake server's answer and
        # renamed to the marked format; the datetime prefix is byte-for-byte
        # the original (IDENT-04 / C4).
        cat_files = [n for n in names if n.startswith("20261112_06_") and "cat" in n]
        assert len(cat_files) == 2, f"cat event files: {cat_files}"
        for n in cat_files:
            assert f"cat ({FAKE_NAME})" in n, f"cat file not named: {n}"
            # Round-trip: the composed name matches the web app's regex.
            from compactor.grouping import EVENT_FILENAME_RE

            m = EVENT_FILENAME_RE.match(n)
            assert m is not None, f"composed name breaks EVENT_FILENAME_RE: {n}"
            assert m.group(5) == f"cat ({FAKE_NAME})"

        # The opossum event is marked (No Name) — never named (IDENT-02).
        opossum_files = [n for n in names if "opossum (No Name)" in n]
        assert len(opossum_files) == 3
        # The dog event is marked (No Name) too.
        assert len([n for n in names if "dog (No Name)" in n]) == 1
        # Non-event files survive untouched.
        assert "notes.txt" in names

        # LLM call count: exactly the cat event's probes (2 images -> 2
        # probes -> 2 calls). Opossum/dog make NO calls.
        assert len(server.requests) == 2, (
            f"expected 2 LLM calls (cat probes only), observed {len(server.requests)}"
        )

    def test_cat_event_unnamed_when_server_unreachable(self, burst_dir, cfg_dir):
        """D-02 fallback end-to-end: with no server reachable, every probe
        fails (D-06 retries exhausted) and the cat event lands as (UnNamed) —
        still culled and renamed, the run does not abort."""
        cfg_path = cfg_dir[1]
        # Port 1 is discard — nothing listens; connection refused.
        _write_cfg(cfg_path, burst_dir, "http://127.0.0.1:1")

        proc = _run_cli(["--config", str(cfg_path), "--apply"])
        assert proc.returncode == 0, f"stderr: {proc.stderr}"

        names = sorted(p.name for p in Path(burst_dir).iterdir())
        cat_files = [n for n in names if "cat" in n and "(" in n]
        assert len(cat_files) == 2, f"cat files: {cat_files}"
        for n in cat_files:
            assert "cat (UnNamed)" in n, f"cat event not (UnNamed): {n}"
        # The opossum event is still marked (No Name) — the run completed.
        assert len([n for n in names if "opossum (No Name)" in n]) == 3
