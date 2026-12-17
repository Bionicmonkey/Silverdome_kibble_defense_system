"""Command-line interface for the compactor (argparse, stdlib).

Exit codes: 0 success; 1 config error (ConfigError caught — message to
stderr, no traceback). Phase 1 is DRY-RUN ONLY (SAFE-01): no --apply flag
and no deletion code exists anywhere in the package.

Pipeline (Task 4): load config -> --events-dir override -> scan_events
(MonitorAppweb's enumerator+grouper via the seam) -> select_kept (pure
curve) per event -> RunReport -> console (D-08).
"""

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

from compactor.config import ConfigError, load_config, validate_events_dir
from compactor.cull import select_kept
from compactor.report import RunReport, format_run_report
from compactor.scanner import scan_events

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

    logger.debug("resolved config: %r", cfg)

    # Single timestamp for the whole run (D-09 per-event granularity).
    run_time = datetime.now()

    # MonitorAppweb's enumerator + grouper via the seam — zero reimplementation.
    events = scan_events(cfg, run_time)

    rows = []
    total_would_cull = 0
    for ev in events:
        timestamps = [m["datetime"] for m in ev.members]
        kept_idx = select_kept(timestamps, cfg.cull_curve)
        would_cull = len(ev.members) - len(kept_idx)
        total_would_cull += would_cull
        rows.append(
            {
                "date_str": ev.date_str,
                "animal": ev.animal,
                "images": ev.event_count,
                "would_cull": would_cull,
                "kept": len(kept_idx),
            }
        )

    report = RunReport(
        run_time=run_time.isoformat(),
        events_dir=cfg.events_dir,
        dry_run=True,  # SAFE-01: Phase 1 has NO --apply flag and no deletion code.
        events=rows,
        totals={
            "events": len(events),
            "images_would_be_culled": total_would_cull,
        },
    )
    print(format_run_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())