"""Command-line interface for the compactor (argparse, stdlib).

Exit codes: 0 success; 1 config error (ConfigError caught — message to
stderr, no traceback). Phase 1 is DRY-RUN ONLY (SAFE-01): no --apply flag
and no deletion code exists anywhere in the package.
"""

import argparse
import logging
import sys
from pathlib import Path

from compactor.config import ConfigError, load_config, validate_events_dir

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """Argparse skeleton (CONF-01: --events-dir overrides the config file)."""
    parser = argparse.ArgumentParser(
        prog="compactor",
        description=(
            "Periodic event-folder manager for the Silverdome Kibble Defense "
            "System. Phase 1: dry-run scan + cull-curve counts only — no files "
            "are modified."
        ),
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("compactor.json"),
        help="JSON config file (default: compactor.json relative to CWD)",
    )
    parser.add_argument(
        "--events-dir",
        type=Path,
        default=None,
        help="Override the config file's events_dir (CONF-01)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="DEBUG-level logging",
    )
    return parser


def main(argv=None) -> int:
    """Entry point. Returns the process exit code."""
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )

    try:
        cfg = load_config(args.config)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.events_dir is not None:
        # CONF-01: the CLI override wins over the config file value.
        cfg.events_dir = validate_events_dir(str(args.events_dir))

    # Task 4 wires the scan -> cull -> report pipeline here. For Task 3 the
    # CLI resolves + validates config and reports the resolved summary.
    logger.debug("resolved config: %r", cfg)
    print(f"config file:      {args.config}")
    print(f"events dir:       {cfg.events_dir}")
    print(f"cull curve tiers: {len(cfg.cull_curve)}")
    print(f"probe count:      {cfg.probe_count}")
    print(f"ollama endpoint:  {cfg.ollama_endpoint} (model {cfg.ollama_model})")
    print("mode: DRY RUN — no files modified (Phase 1)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())