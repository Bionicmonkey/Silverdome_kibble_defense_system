"""Config validation tests (CONF-01/02/03, D-03, D-07, D-10).

Fail-fast ConfigError semantics:
  - events_dir must exist and be a directory (message names the path)
  - cull_curve: strictly ascending max_distance_seconds, null LAST tier only,
    keep_every >= 1
  - probe_count >= 1
  - ollama endpoint must carry an http(s) scheme
  - effective_settling_threshold(None) derives 3 * EVENT_GAP_SECONDS from the
    IMPORTED constant (D-07) — never a literal
"""

import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))

from compactor.config import (
    ConfigError,
    effective_settling_threshold,
    load_config,
)
from compactor.grouping import EVENT_GAP_SECONDS

SHIPPED_CONFIG = PROJECT_ROOT / "compactor.json"


@pytest.fixture(autouse=True)
def restore_events_dir():
    """scan_events/set_events_dir mutate MonitorApp.config.EVENTS_DIR — restore it."""
    from MonitorApp import config as monitor_config

    original = monitor_config.EVENTS_DIR
    yield
    monitor_config.EVENTS_DIR = original


def write_config(tmp_path, payload):
    p = tmp_path / "cfg.json"
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def valid_payload(events_dir, curve=None):
    if curve is None:
        curve = [
            {"max_distance_seconds": 60, "keep_every": 1},
            {"max_distance_seconds": 240, "keep_every": 4},
            {"max_distance_seconds": 480, "keep_every": 6},
            {"max_distance_seconds": None, "keep_every": 10},
        ]
    return {
        "events_dir": str(events_dir),
        "settling_threshold_seconds": None,
        "cull_curve": curve,
        "probe_count": 3,
        "ollama": {
            "endpoint": "http://127.0.0.1:11434",
            "model": "qwencritter25",
            "timeout_seconds": 120,
            "keep_alive": "5m",
            "num_ctx": None,
        },
    }


class TestShippedConfig:
    def test_load_config_on_shipped_json(self):
        cfg = load_config(SHIPPED_CONFIG)
        assert cfg.events_dir
        assert len(cfg.cull_curve) == 4
        assert cfg.cull_curve[-1].max_distance_seconds is None
        assert all(tier.keep_every >= 1 for tier in cfg.cull_curve)
        assert cfg.ollama_endpoint.startswith("http://")
        assert cfg.ollama_model == "qwencritter25"

    def test_effective_settling_threshold_derives_from_gap(self):
        """D-07: None -> 3 * EVENT_GAP_SECONDS (imported constant, not literal)."""
        cfg = load_config(SHIPPED_CONFIG)
        assert cfg.settling_threshold_seconds is None
        assert effective_settling_threshold(cfg) == 3 * EVENT_GAP_SECONDS

    def test_effective_settling_threshold_explicit_wins(self):
        cfg = load_config(SHIPPED_CONFIG)
        cfg.settling_threshold_seconds = 42
        assert effective_settling_threshold(cfg) == 42

    def test_missing_optional_keys_get_defaults(self, tmp_path):
        """Minimal config (events_dir + cull_curve only) loads with defaults."""
        p = write_config(tmp_path, {
            "events_dir": str(tmp_path),
            "cull_curve": [
                {"max_distance_seconds": 60, "keep_every": 1},
                {"max_distance_seconds": None, "keep_every": 10},
            ],
        })
        cfg = load_config(p)
        assert cfg.probe_count >= 1
        assert cfg.ollama_endpoint  # defaulted, not empty
        assert cfg.settling_threshold_seconds is None


class TestValidation:
    def test_descending_curve_raises(self, tmp_path):
        payload = valid_payload(tmp_path, curve=[
            {"max_distance_seconds": 240, "keep_every": 4},
            {"max_distance_seconds": 60, "keep_every": 1},
            {"max_distance_seconds": None, "keep_every": 10},
        ])
        with pytest.raises(ConfigError):
            load_config(write_config(tmp_path, payload))

    def test_keep_every_zero_raises(self, tmp_path):
        payload = valid_payload(tmp_path, curve=[
            {"max_distance_seconds": 60, "keep_every": 0},
            {"max_distance_seconds": None, "keep_every": 10},
        ])
        with pytest.raises(ConfigError):
            load_config(write_config(tmp_path, payload))

    def test_missing_null_last_tier_raises(self, tmp_path):
        payload = valid_payload(tmp_path, curve=[
            {"max_distance_seconds": 60, "keep_every": 1},
            {"max_distance_seconds": 240, "keep_every": 4},
        ])
        with pytest.raises(ConfigError):
            load_config(write_config(tmp_path, payload))

    def test_missing_events_dir_raises(self, tmp_path):
        payload = valid_payload(tmp_path)
        del payload["events_dir"]
        with pytest.raises(ConfigError):
            load_config(write_config(tmp_path, payload))

    def test_nonexistent_events_dir_raises_with_path(self, tmp_path):
        missing = tmp_path / "no_such_dir"
        payload = valid_payload(missing)
        with pytest.raises(ConfigError) as excinfo:
            load_config(write_config(tmp_path, payload))
        assert str(missing) in str(excinfo.value), (
            "ConfigError message must name the offending path"
        )

    def test_events_dir_file_not_dir_raises(self, tmp_path):
        not_a_dir = tmp_path / "a_file.txt"
        not_a_dir.write_text("x", encoding="utf-8")
        payload = valid_payload(not_a_dir)
        with pytest.raises(ConfigError):
            load_config(write_config(tmp_path, payload))


class TestCliOverride:
    def test_events_dir_override_wins(self, tmp_path, capsys):
        """CONF-01: --events-dir overrides the config file value."""
        from compactor.cli import main

        rc = main(["--config", str(SHIPPED_CONFIG), "--events-dir", str(tmp_path)])
        assert rc == 0
        out = capsys.readouterr().out
        assert str(tmp_path) in out, "report must show the overridden events dir"
        # Empty override dir -> zero events, clean exit (SAFE-02 Totals line).
        assert "Events processed: 0" in out