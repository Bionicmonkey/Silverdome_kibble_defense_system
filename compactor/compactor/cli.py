"""Command-line interface for the compactor (argparse, stdlib).

Exit codes (Plan 01-03 Task 4 error contract — no Python traceback ever
reaches the user for an expected failure):
  0  success (per-event errors are reported in the report's Errors section,
     not via exit code — a run with errors still completed)
  1  config/usage error (ConfigError or argparse usage error — clean
     "compactor:"-prefixed stderr message)
  2  unexpected error (bug signal — "compactor: unexpected error: <type>: <msg>")
DRY-RUN is the DEFAULT (SAFE-01): the mutating --apply path is opt-in and must
never become the default or be implied by a missing flag.

Pipeline: load config -> --events-dir override -> scan_events (MonitorAppweb's
enumerator+grouper via the seam) -> dry-run: select_kept (pure curve) counts
per event; --apply: pipeline.apply_events (the atomic rename-before-delete
pass) -> RunReport -> console (D-08).
"""

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

from compactor.config import (
    ConfigError,
    effective_settling_threshold,
    load_config,
    validate_events_dir,
)
from compactor.cull import select_kept
from compactor.pipeline import apply_events
from compactor.report import (
    EventRow,
    RunReport,
    format_cull_curve_summary,
    format_run_report,
)
from compactor.scanner import scan_events

logger = logging.getLogger(__name__)


class _CleanArgumentParser(argparse.ArgumentParser):
    """ArgumentParser with the plan's exit-code contract: usage errors exit 1
    (not argparse's default 2) with a clean "compactor:"-prefixed message —
    the contract is 0 success / 1 config-usage / 2 unexpected (Plan 01-03
    Task 4). No traceback, no bare usage dump."""

    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"compactor: usage error: {message}", file=sys.stderr)
        raise SystemExit(1)


def build_parser() -> argparse.ArgumentParser:
    """Argparse skeleton (CONF-01: --events-dir overrides the config file)."""
    parser = _CleanArgumentParser(
        prog="compactor",
        description=(
            "Periodic event-folder manager for the Silverdome Kibble Defense "
            "System. Dry-run by default (scan + cull-curve counts only); "
            "--apply performs the destructive cull+rename pass."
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
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Perform the destructive cull+rename pass (default: dry-run)",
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
        # Expected failure — clean message, exit 1, NEVER a traceback.
        print(f"compactor: config error: {exc}", file=sys.stderr)
        return 1

    if args.events_dir is not None:
        # CONF-01: the CLI override wins over the config file value.
        try:
            cfg.events_dir = validate_events_dir(str(args.events_dir))
        except ConfigError as exc:
            print(f"compactor: config error: {exc}", file=sys.stderr)
            return 1

    logger.debug("resolved config: %r", cfg)

    # Single timestamp for the whole run (D-09 per-event granularity).
    run_time = datetime.now()

    # MonitorAppweb's enumerator + grouper via the seam — zero reimplementation.
    try:
        events = scan_events(cfg, run_time)
    except Exception as exc:
        # Unexpected failure — bug signal (exit 2), never a raw traceback.
        print(
            f"compactor: unexpected error: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 2

    if args.apply:
        # Mutating path (opt-in, SAFE-01): pipeline.apply_events performs the
        # atomic rename-before-delete pass. Per-event errors are isolated (SAFE-02).
        report = apply_events(events, cfg, run_time)
    else:
        # Dry-run (the DEFAULT): select_kept-for-counts, no filesystem mutation.
        # Per-event error isolation (SAFE-02): one bad event never aborts the run.
        rows = []
        errors = []
        for ev in events:
            try:
                timestamps = [m["datetime"] for m in ev.members]
                kept_idx = select_kept(timestamps, cfg.cull_curve)
                would_cull = len(ev.members) - len(kept_idx)
                status = "skipped-in-progress" if ev.in_progress else "processed"
                rows.append(
                    EventRow(
                        date_str=ev.date_str,
                        animal=ev.animal,
                        images=ev.event_count,
                        would_cull=would_cull,
                        kept=len(kept_idx),
                        status=status,
                    )
                )
            except Exception as exc:  # isolation boundary — record and continue
                errors.append(f"{ev.date_str} {ev.animal}: {exc}")
                rows.append(
                    EventRow(
                        date_str=ev.date_str,
                        animal=ev.animal,
                        images=ev.event_count,
                        would_cull=0,
                        kept=0,
                        status="error",
                    )
                )

        report = RunReport(
            run_time=run_time.isoformat(),
            events_dir=cfg.events_dir,
            dry_run=not args.apply,  # SAFE-01: dry-run is the default.
            settling_threshold=effective_settling_threshold(cfg),
            cull_curve_summary=format_cull_curve_summary(cfg.cull_curve),
            events=rows,
            errors=errors,
        )
    print(format_run_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())