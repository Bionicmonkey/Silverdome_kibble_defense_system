"""Config validation surface tests (CONF-02, CONF-03, D-03).

One test per validation rule: each invalid shape raises a ConfigError whose
message names the offending key (fail-fast, never a traceback). Plus the
CONF-03 tunability proof: cull_curve / settling_threshold_seconds / probe_count
are tunable by editing the JSON alone — no code changes.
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

from compactor.config import ConfigError, load_config

SHIPPED_CONFIG = PROJECT_ROOT / "compactor.json"


def valid_payload(events_dir, **overrides):
    payload = {
        "events_dir": str(events_dir),
        "settling_threshold_seconds": None,
        "cull_curve": [
            {"max_distance_seconds": 60, "keep_every": 1},
            {"max_distance_seconds": 240, "keep_every": 4},
            {"max_distance_seconds": 480, "keep_every": 6},
            {"max_distance_seconds": None, "keep_every": 10},
        ],
        "probe_count": 3,
        "ollama": {
            "endpoint": "http://192.168.1.186:11434",
            "model": "qwencritter25",
            "timeout_seconds": 120,
            "keep_alive": "5m",
            "num_ctx": None,
        },
    }
    payload.update(overrides)
    return payload


def write_config(tmp_path, payload):
    p = tmp_path / "cfg.json"
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


class TestValidationRules:
    """Each invalid shape raises ConfigError naming the offending key."""

    def test_descending_curve_raises_naming_key(self, tmp_path):
        payload = valid_payload(tmp_path, cull_curve=[
            {"max_distance_seconds": 240, "keep_every": 4},
            {"max_distance_seconds": 60, "keep_every": 1},
            {"max_distance_seconds": None, "keep_every": 10},
        ])
        with pytest.raises(ConfigError) as excinfo:
            load_config(write_config(tmp_path, payload))
        assert "cull_curve" in str(excinfo.value)

    def test_keep_every_zero_raises_naming_key(self, tmp_path):
        payload = valid_payload(tmp_path, cull_curve=[
            {"max_distance_seconds": 60, "keep_every": 0},
            {"max_distance_seconds": None, "keep_every": 10},
        ])
        with pytest.raises(ConfigError) as excinfo:
            load_config(write_config(tmp_path, payload))
        assert "keep_every" in str(excinfo.value)

    def test_missing_null_last_tier_raises_naming_key(self, tmp_path):
        payload = valid_payload(tmp_path, cull_curve=[
            {"max_distance_seconds": 60, "keep_every": 1},
            {"max_distance_seconds": 240, "keep_every": 4},
        ])
        with pytest.raises(ConfigError) as excinfo:
            load_config(write_config(tmp_path, payload))
        assert "cull_curve" in str(excinfo.value)

    def test_negative_settling_raises_naming_key(self, tmp_path):
        payload = valid_payload(tmp_path, settling_threshold_seconds=-5)
        with pytest.raises(ConfigError) as excinfo:
            load_config(write_config(tmp_path, payload))
        assert "settling_threshold_seconds" in str(excinfo.value)

    def test_bad_endpoint_scheme_raises_naming_key(self, tmp_path):
        payload = valid_payload(tmp_path)
        payload["ollama"]["endpoint"] = "ftp://192.168.1.186:11434"
        with pytest.raises(ConfigError) as excinfo:
            load_config(write_config(tmp_path, payload))
        assert "ollama.endpoint" in str(excinfo.value)

    def test_empty_model_raises_naming_key(self, tmp_path):
        payload = valid_payload(tmp_path)
        payload["ollama"]["model"] = ""
        with pytest.raises(ConfigError) as excinfo:
            load_config(write_config(tmp_path, payload))
        assert "ollama.model" in str(excinfo.value)

    def test_probe_count_zero_raises_naming_key(self, tmp_path):
        payload = valid_payload(tmp_path, probe_count=0)
        with pytest.raises(ConfigError) as excinfo:
            load_config(write_config(tmp_path, payload))
        assert "probe_count" in str(excinfo.value)

    def test_nonexistent_events_dir_raises_naming_key(self, tmp_path):
        missing = tmp_path / "no_such_dir"
        payload = valid_payload(missing)
        with pytest.raises(ConfigError) as excinfo:
            load_config(write_config(tmp_path, payload))
        assert "events_dir" in str(excinfo.value)


class TestDefaults:
    def test_endpoint_default_is_lan_address(self, tmp_path):
        """CONF-02: the endpoint default ships as http://192.168.1.186:11434."""
        payload = {
            "events_dir": str(tmp_path),
            "cull_curve": [
                {"max_distance_seconds": 60, "keep_every": 1},
                {"max_distance_seconds": None, "keep_every": 10},
            ],
        }
        cfg = load_config(write_config(tmp_path, payload))
        assert cfg.ollama_endpoint == "http://192.168.1.186:11434"
        assert cfg.ollama_model == "qwencritter25"


class TestJsonOnlyTunability:
    def test_curve_settling_probe_tunable_by_json_alone(self, tmp_path):
        """CONF-03: cull_curve, settling_threshold_seconds, probe_count are
        tunable by editing the JSON alone — no code changes (success criterion 5).
        """
        shipped = json.loads(SHIPPED_CONFIG.read_text(encoding="utf-8"))
        # Mutate ONLY the JSON.
        shipped["settling_threshold_seconds"] = 999
        shipped["probe_count"] = 7
        shipped["cull_curve"] = [
            {"max_distance_seconds": 30, "keep_every": 1},
            {"max_distance_seconds": None, "keep_every": 5},
        ]
        p = tmp_path / "mutated.json"
        p.write_text(json.dumps(shipped), encoding="utf-8")

        cfg = load_config(p)
        assert cfg.settling_threshold_seconds == 999
        assert cfg.probe_count == 7
        assert len(cfg.cull_curve) == 2
        assert cfg.cull_curve[0].max_distance_seconds == 30
        assert cfg.cull_curve[0].keep_every == 1
        assert cfg.cull_curve[1].max_distance_seconds is None
        assert cfg.cull_curve[1].keep_every == 5
