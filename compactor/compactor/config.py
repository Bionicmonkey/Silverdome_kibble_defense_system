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
    # Phase 2 identification keys (02-01). Defaults live on the dataclass so
    # existing keyword construction (test_settling/test_parity/test_seam) keeps
    # working; load_config also applies them via raw.get(key, default).
    prompt_file: str = "identify_prompt.txt"  # D-08: user-provided prompt path
    probe_margin: int = 3  # D-12: outlier-end exclusion margin for probes
    identify_retries: int = 3  # D-02: LLM identify retry count
    # Plan 02-03 (T-02-09): the audit log for destructive operations. A
    # RELATIVE audit_log resolves against the config file's parent directory
    # (resolve_audit_log), mirroring prompt_file — never the events dir.
    # Set to None to disable audit logging entirely.
    audit_log: Optional[str] = "audit.jsonl"
    # Set by load_config to the config file's path (02-02): a RELATIVE
    # prompt_file resolves against this file's parent directory, not the cwd,
    # so the CLI works from any directory. None for direct dataclass
    # construction (tests) — resolve_prompt_file then falls back to the cwd.
    config_path: Optional[str] = None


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


def validate_config(cfg: CompactorConfig) -> None:
    """Validate a fully-built CompactorConfig (CONF-01/02/03, D-03).

    Fail-fast: every invalid shape raises a ConfigError naming the offending
    key — never a traceback, never a silent wrong default. This is the SINGLE
    source of truth for value validation; load_config() delegates to it after
    building the dataclass. Mutates cfg.events_dir to the resolved path (CONF-01).
    """
    # --- events_dir (CONF-01, D-03: the config file is definitive) ---
    cfg.events_dir = validate_events_dir(cfg.events_dir)

    # --- settling_threshold_seconds (D-07: None => 3 x EVENT_GAP_SECONDS) ---
    if cfg.settling_threshold_seconds is not None:
        _require_int(cfg.settling_threshold_seconds, "settling_threshold_seconds", minimum=0)

    # --- cull_curve (CONF-03): non-empty; keep_every >= 1; max_distance_seconds
    # strictly ascending; the LAST tier must be null (unbounded) ---
    if not cfg.cull_curve:
        raise ConfigError("cull_curve must be a non-empty list of tiers (CONF-03)")
    prev_max = None
    for i, tier in enumerate(cfg.cull_curve):
        _require_int(tier.keep_every, f"cull_curve[{i}].keep_every", minimum=1)
        if tier.max_distance_seconds is not None:
            _require_int(tier.max_distance_seconds, f"cull_curve[{i}].max_distance_seconds", minimum=0)
            if prev_max is not None and tier.max_distance_seconds <= prev_max:
                raise ConfigError(
                    f"cull_curve[{i}].max_distance_seconds must be strictly ascending "
                    f"(got {tier.max_distance_seconds} after {prev_max})"
                )
            prev_max = tier.max_distance_seconds
        elif i != len(cfg.cull_curve) - 1:
            raise ConfigError(
                "cull_curve: a null max_distance_seconds tier (unbounded) is only "
                "allowed as the LAST tier"
            )
    if cfg.cull_curve[-1].max_distance_seconds is not None:
        raise ConfigError(
            "cull_curve: the LAST tier must have max_distance_seconds null (unbounded), "
            "otherwise images beyond the final boundary fall off the curve"
        )

    # --- probe_count (reserved for Phase 2; CONF-03) ---
    _require_int(cfg.probe_count, "probe_count", minimum=1)

    # --- ollama (CONF-02 keys reserved; Phase 1 makes NO Ollama calls) ---
    if not isinstance(cfg.ollama_endpoint, str) or not (
        cfg.ollama_endpoint.startswith("http://") or cfg.ollama_endpoint.startswith("https://")
    ):
        raise ConfigError(f"ollama.endpoint must start with http:// or https://, got: {cfg.ollama_endpoint!r}")
    if not isinstance(cfg.ollama_model, str) or not cfg.ollama_model.strip():
        raise ConfigError(f"ollama.model must be a non-empty string, got: {cfg.ollama_model!r}")
    _require_int(cfg.ollama_timeout_seconds, "ollama.timeout_seconds", minimum=1)
    if not isinstance(cfg.ollama_keep_alive, str) or not cfg.ollama_keep_alive.strip():
        raise ConfigError(f"ollama.keep_alive must be a non-empty string, got: {cfg.ollama_keep_alive!r}")
    if cfg.ollama_num_ctx is not None:
        _require_int(cfg.ollama_num_ctx, "ollama.num_ctx", minimum=1)

    # --- Phase 2 identification keys (02-01) ---
    _require_int(cfg.probe_margin, "probe_margin", minimum=0)
    _require_int(cfg.identify_retries, "identify_retries", minimum=0)
    if not isinstance(cfg.prompt_file, str) or not cfg.prompt_file.strip():
        raise ConfigError(f"prompt_file must be a non-empty string, got: {cfg.prompt_file!r}")
    # --- audit log (Plan 02-03, T-02-09) ---
    # None disables audit logging; otherwise must be a non-empty string.
    if cfg.audit_log is not None:
        if not isinstance(cfg.audit_log, str) or not cfg.audit_log.strip():
            raise ConfigError(f"audit_log must be a non-empty string or null, got: {cfg.audit_log!r}")


def resolve_prompt_file(cfg: CompactorConfig) -> Path:
    """Resolve cfg.prompt_file to an absolute path (02-02, D-08).

    A RELATIVE prompt_file resolves against the PARENT DIRECTORY OF THE CONFIG
    FILE (cfg.config_path), not the cwd, so the CLI works from any directory.
    An absolute prompt_file is used as-is. When config_path is unknown (direct
    dataclass construction in tests), falls back to the cwd.
    """
    p = Path(cfg.prompt_file)
    if p.is_absolute():
        return p
    if cfg.config_path:
        return Path(cfg.config_path).parent / p
    return Path.cwd() / p


def resolve_audit_log(cfg: CompactorConfig) -> Optional[Path]:
    """Resolve cfg.audit_log to an absolute path (Plan 02-03, T-02-09).

    Mirrors resolve_prompt_file: a RELATIVE audit_log resolves against the
    PARENT DIRECTORY OF THE CONFIG FILE (cfg.config_path), not the cwd, so
    the CLI works from any directory and the audit log never lands inside the
    events dir (the plan's safety prohibition). An absolute audit_log is used
    as-is. When config_path is unknown (direct dataclass construction in
    tests), falls back to the cwd.

    Returns None when cfg.audit_log is None (audit disabled), so
    pipeline.py passes None into audit.configure and the no-op branch engages.
    """
    if cfg.audit_log is None:
        return None
    p = Path(cfg.audit_log)
    if p.is_absolute():
        return p
    if cfg.config_path:
        return Path(cfg.config_path).parent / p
    return Path.cwd() / p


def load_config(path: Path) -> CompactorConfig:
    """Load + validate the JSON config at path (D-10). Raises ConfigError.

    Parsing + shape checks + default application happen here; ALL value
    validation is delegated to validate_config() (the single source of truth).
    """
    path = Path(path)
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except FileNotFoundError:
        raise ConfigError(f"config file not found: {path}")
    except json.JSONDecodeError as exc:
        raise ConfigError(f"config file is not valid JSON: {path}: {exc}")
    except UnicodeDecodeError as exc:
        # Hardening (Plan 01-03 Task 4): a binary/non-UTF8 config file must
        # fail as a clean ConfigError, never a raw traceback.
        raise ConfigError(f"config file is not valid UTF-8 text: {path}: {exc}")
    except OSError as exc:
        raise ConfigError(f"config file could not be read: {path}: {exc}")
    if not isinstance(raw, dict):
        raise ConfigError(f"config file must contain a JSON object: {path}")

    # --- shape checks (raw JSON structure) ---
    curve_raw = raw.get("cull_curve")
    if not isinstance(curve_raw, list) or not curve_raw:
        raise ConfigError("cull_curve must be a non-empty list of tiers (CONF-03)")
    for i, tier_raw in enumerate(curve_raw):
        if not isinstance(tier_raw, dict):
            raise ConfigError(f"cull_curve[{i}] must be an object")
    ollama_raw = raw.get("ollama", {})
    if not isinstance(ollama_raw, dict):
        raise ConfigError("ollama must be an object")

    # --- apply defaults + build the dataclass ---
    # CONF-02: the endpoint default ships now (http://192.168.1.186:11434,
    # matching newdetector's system.json); the VALUE is a Phase 2 decision.
    cfg = CompactorConfig(
        events_dir=raw.get("events_dir", ""),
        settling_threshold_seconds=raw.get("settling_threshold_seconds", None),
        cull_curve=[
            CullTier(
                max_distance_seconds=tier_raw.get("max_distance_seconds", None),
                keep_every=tier_raw.get("keep_every"),
            )
            for tier_raw in curve_raw
        ],
        probe_count=raw.get("probe_count", 3),
        ollama_endpoint=ollama_raw.get("endpoint", "http://192.168.1.186:11434"),
        ollama_model=ollama_raw.get("model", "qwencritter25"),
        ollama_timeout_seconds=ollama_raw.get("timeout_seconds", 120),
        ollama_keep_alive=ollama_raw.get("keep_alive", "5m"),
        ollama_num_ctx=ollama_raw.get("num_ctx", None),
        prompt_file=raw.get("prompt_file", "identify_prompt.txt"),
        probe_margin=raw.get("probe_margin", 3),
        identify_retries=raw.get("identify_retries", 3),
        audit_log=raw.get("audit_log", "audit.jsonl"),
        config_path=str(path),
    )

    # --- value validation (fail-fast, names the offending key) ---
    validate_config(cfg)
    return cfg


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