"""Configuration loading for the compactor (CONF-01/02/03, D-03, D-10).

JSON config file (D-10 — matches the ecosystem convention: newdetector's
system.json / animals.json; no pydantic, plain dataclasses + json).

The config file is DEFINITIVE for the events directory (D-03); the CLI
--events-dir flag overrides it (CONF-01). Validation is fail-fast: invalid
config raises ConfigError with a message naming the offending value — never
a traceback, never a silent wrong default.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

# D-07 / GROUP-02: the event gap is IMPORTED via the seam (compactor.grouping
# re-exports MonitorApp.grouping.EVENT_GAP_SECONDS) — never a literal here,
# so the derived settling threshold tracks the gap if it ever changes.
from compactor.grouping import EVENT_GAP_SECONDS


class ConfigError(Exception):
    """Raised when the config file is missing keys, has invalid values, or
    points at a nonexistent events directory (fail-fast, D-03)."""


@dataclass
class CullTier:
    """One step of the distance-based keep-rate curve (CONF-03).

    max_distance_seconds: images whose distance-from-nearest-boundary is
    <= this value fall in this tier. None = unbounded (must be the LAST
    tier — validated).
    keep_every: keep 1 of every N images in this tier (1 = keep all).
    """

    max_distance_seconds: Optional[int]
    keep_every: int


@dataclass
class CompactorConfig:
    """Validated compactor configuration (one per run)."""

    events_dir: str  # CONF-01 — authoritative per D-03
    settling_threshold_seconds: Optional[int]  # None => 3 x EVENT_GAP_SECONDS (D-07)
    cull_curve: List[CullTier]  # CONF-03
    probe_count: int  # reserved for Phase 2 (CONF-03)
    ollama_endpoint: str  # CONF-02 keys reserved; Phase 1 makes NO Ollama calls
    ollama_model: str
    ollama_timeout_seconds: int
    ollama_keep_alive: str
    ollama_num_ctx: Optional[int]


def _require_int(value, name, minimum=None):
    """Validate an integer field; raise ConfigError naming the field."""
    if not isinstance(value, int) or isinstance(value, bool):
        raise ConfigError(f"{name} must be an integer, got: {value!r}")
    if minimum is not None and value < minimum:
        raise ConfigError(f"{name} must be >= {minimum}, got: {value!r}")
    return value


def validate_events_dir(value) -> str:
    """CONF-01 / D-03: events_dir must be a non-empty string resolving to an
    existing directory. Returns the resolved path string; raises ConfigError
    naming the path otherwise. Used for both the config file value and the
    --events-dir CLI override."""
    if not isinstance(value, str) or not value.strip():
        raise ConfigError("events_dir must be a non-empty string (CONF-01)")
    resolved = Path(value).resolve()
    if not resolved.is_dir():
        raise ConfigError(f"events_dir does not exist or is not a directory: {resolved}")
    return str(resolved)


def load_config(path: Path) -> CompactorConfig:
    """Load + validate the JSON config at path (D-10). Raises ConfigError."""
    path = Path(path)
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except FileNotFoundError:
        raise ConfigError(f"config file not found: {path}")
    except json.JSONDecodeError as exc:
        raise ConfigError(f"config file is not valid JSON: {path}: {exc}")
    except OSError as exc:
        raise ConfigError(f"config file could not be read: {path}: {exc}")
    if not isinstance(raw, dict):
        raise ConfigError(f"config file must contain a JSON object: {path}")

    # --- events_dir (CONF-01, D-03: the config file is definitive) ---
    events_dir = validate_events_dir(raw.get("events_dir", ""))

    # --- settling_threshold_seconds (D-07: None => 3 x EVENT_GAP_SECONDS) ---
    settling = raw.get("settling_threshold_seconds", None)
    if settling is not None:
        _require_int(settling, "settling_threshold_seconds", minimum=0)

    # --- cull_curve (CONF-03): non-empty; keep_every >= 1; max_distance_seconds
    # strictly ascending; the LAST tier must be null (unbounded) ---
    curve_raw = raw.get("cull_curve")
    if not isinstance(curve_raw, list) or not curve_raw:
        raise ConfigError("cull_curve must be a non-empty list of tiers (CONF-03)")
    curve: List[CullTier] = []
    prev_max = None
    for i, tier_raw in enumerate(curve_raw):
        if not isinstance(tier_raw, dict):
            raise ConfigError(f"cull_curve[{i}] must be an object")
        max_dist = tier_raw.get("max_distance_seconds", None)
        keep_every = _require_int(tier_raw.get("keep_every"), f"cull_curve[{i}].keep_every", minimum=1)
        if max_dist is not None:
            _require_int(max_dist, f"cull_curve[{i}].max_distance_seconds", minimum=0)
            if prev_max is not None and max_dist <= prev_max:
                raise ConfigError(
                    f"cull_curve[{i}].max_distance_seconds must be strictly ascending "
                    f"(got {max_dist} after {prev_max})"
                )
            prev_max = max_dist
        elif i != len(curve_raw) - 1:
            raise ConfigError(
                "cull_curve: a null max_distance_seconds tier (unbounded) is only "
                "allowed as the LAST tier"
            )
        curve.append(CullTier(max_distance_seconds=max_dist, keep_every=keep_every))
    if curve[-1].max_distance_seconds is not None:
        raise ConfigError(
            "cull_curve: the LAST tier must have max_distance_seconds null (unbounded), "
            "otherwise images beyond the final boundary fall off the curve"
        )

    # --- probe_count (reserved for Phase 2; CONF-03) ---
    probe_count = _require_int(raw.get("probe_count", 3), "probe_count", minimum=1)

    # --- ollama (CONF-02 keys reserved; Phase 1 makes NO Ollama calls) ---
    ollama_raw = raw.get("ollama", {})
    if not isinstance(ollama_raw, dict):
        raise ConfigError("ollama must be an object")
    endpoint = ollama_raw.get("endpoint", "http://127.0.0.1:11434")
    if not isinstance(endpoint, str) or not (
        endpoint.startswith("http://") or endpoint.startswith("https://")
    ):
        raise ConfigError(f"ollama.endpoint must start with http:// or https://, got: {endpoint!r}")
    model = ollama_raw.get("model", "qwencritter25")
    if not isinstance(model, str) or not model.strip():
        raise ConfigError(f"ollama.model must be a non-empty string, got: {model!r}")
    timeout = _require_int(ollama_raw.get("timeout_seconds", 120), "ollama.timeout_seconds", minimum=1)
    keep_alive = ollama_raw.get("keep_alive", "5m")
    if not isinstance(keep_alive, str) or not keep_alive.strip():
        raise ConfigError(f"ollama.keep_alive must be a non-empty string, got: {keep_alive!r}")
    num_ctx = ollama_raw.get("num_ctx", None)
    if num_ctx is not None:
        _require_int(num_ctx, "ollama.num_ctx", minimum=1)

    return CompactorConfig(
        events_dir=events_dir,
        settling_threshold_seconds=settling,
        cull_curve=curve,
        probe_count=probe_count,
        ollama_endpoint=endpoint,
        ollama_model=model,
        ollama_timeout_seconds=timeout,
        ollama_keep_alive=keep_alive,
        ollama_num_ctx=num_ctx,
    )


def effective_settling_threshold(cfg: CompactorConfig) -> int:
    """D-07 / SAFE-04: the settling threshold for a run.

    Returns cfg.settling_threshold_seconds when set; otherwise derives
    3 x EVENT_GAP_SECONDS from the IMPORTED MonitorAppweb constant (never a
    literal 360 or 120 here) so the threshold tracks the gap automatically
    if the gap ever changes (e.g. 120 -> 200 => 600).
    """
    if cfg.settling_threshold_seconds is not None:
        return cfg.settling_threshold_seconds
    return 3 * EVENT_GAP_SECONDS