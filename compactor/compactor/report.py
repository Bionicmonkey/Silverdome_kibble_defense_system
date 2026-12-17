"""Console run report (D-08: console-only in Phase 1 — no file artifact).

SAFE-01: Phase 1 is dry-run only; the report header states it. Plan 01-02
upgrades this to the full SAFE-02 structure (per-event kept/culled/errors
with the settling filter applied).
"""

from dataclasses import dataclass, field


@dataclass
class RunReport:
    """One compactor run's report.

    events: per-event rows (D-09 granularity) — dicts with keys
    date_str, animal, images, would_cull, kept.
    totals: {"events": int, "images_would_be_culled": int}
    errors: list of error strings (empty in Phase 1 — no destructive ops).
    """

    run_time: str
    events_dir: str
    dry_run: bool
    events: list = field(default_factory=list)
    totals: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)


def format_run_report(report: RunReport) -> str:
    """Format the run report as a console string (D-08)."""
    mode = "DRY RUN (no files modified)" if report.dry_run else "APPLY (files modified)"
    lines = [
        f"=== Compactor Run Report — {mode} ===",
        f"Run time:  {report.run_time}",
        f"Events dir: {report.events_dir}",
        "--- Events ---",
    ]
    for row in report.events:
        lines.append(
            f"{row['date_str']} | {row['animal']} | images={row['images']} | "
            f"would_cull={row['would_cull']} | kept={row['kept']}"
        )
    lines.append("--- Totals ---")
    lines.append(
        f"Events: {report.totals.get('events', 0)} | "
        f"Images would be culled: {report.totals.get('images_would_be_culled', 0)}"
    )
    if report.errors:
        lines.append("--- Errors ---")
        for err in report.errors:
            lines.append(str(err))
    return "\n".join(lines)