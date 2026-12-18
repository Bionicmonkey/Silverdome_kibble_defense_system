"""Console run report (D-08: console-only in Phase 1 — no file artifact).

SAFE-01: Phase 1 is dry-run only; the report header states it.
SAFE-02 (Plan 01-02): the full end-of-run structure — per-event status
(processed | skipped-in-progress | error), the four SAFE-02 totals, and an
errors section. D-09: per-event counts at EventRow granularity.
"""

from dataclasses import dataclass, field

# D-07: the settling label distinguishes the derived default (3 x the imported
# gap) from an explicit config value — the gap itself is imported, never a literal.
from compactor.grouping import EVENT_GAP_SECONDS


@dataclass
class EventRow:
    """One event's row in the run report (D-09 granularity).

    status is one of: processed | skipped-in-progress | error.
    would_cull is the curve's projection for this event (len(members) -
    len(select_kept(...))); for skipped-in-progress events it is shown for
    information but NOT counted in the "Images would be culled" total —
    skipped events are not culled (SAFE-04 semantics, pinned for Phase 2).
    """

    date_str: str
    animal: str
    images: int
    would_cull: int
    kept: int
    status: str
    # Phase 2 apply-mode fields (02-01). Defaults keep existing positional and
    # keyword construction (test_report.py, test_seam.py) working unchanged.
    # `name` is the resolved name for the event (cat name or "No Name"); it is
    # populated by the pipeline and carried for future display layers.
    renamed: int = 0
    culled: int = 0
    name: str = ""


@dataclass
class RunReport:
    """One compactor run's report (SAFE-02 structure)."""

    run_time: str
    events_dir: str
    dry_run: bool
    settling_threshold: int
    cull_curve_summary: str
    events: list = field(default_factory=list)  # list[EventRow]
    errors: list = field(default_factory=list)  # list[str]


def format_cull_curve_summary(cull_curve) -> str:
    """Render the curve as: <=60s keep 1/1 | <=240s keep 1/4 | >480s keep 1/10.

    Bounded tiers render as <=<max>s; the unbounded (null) tier renders as
    ><previous tier's max>s (the boundary it extends beyond).
    """
    parts = []
    prev_max = None
    for tier in cull_curve:
        if tier.max_distance_seconds is not None:
            parts.append(f"<={tier.max_distance_seconds}s keep 1/{tier.keep_every}")
            prev_max = tier.max_distance_seconds
        else:
            boundary = prev_max if prev_max is not None else 0
            parts.append(f">{boundary}s keep 1/{tier.keep_every}")
    return " | ".join(parts)


def _settling_label(threshold: int) -> str:
    """'<n>s (3 x EVENT_GAP_SECONDS=<gap>)' when the threshold IS 3x the
    imported gap (the derived default), else '<n>s (explicit)'."""
    if threshold == 3 * EVENT_GAP_SECONDS:
        return f"{threshold}s (3 x EVENT_GAP_SECONDS={EVENT_GAP_SECONDS})"
    return f"{threshold}s (explicit)"


def format_run_report(report: RunReport) -> str:
    """Format the run report as a console string (D-08, SAFE-02).

    Totals are derived from the event rows:
      - Events processed / skipped / errors: status counts
      - Images would be culled: sum of would_cull over PROCESSED rows only
        (skipped-in-progress events are not culled — SAFE-04 semantics)
    """
    mode = "DRY RUN (no files modified)" if report.dry_run else "APPLY (files modified)"
    lines = [
        f"=== Compactor Run Report — {mode} ===",
        f"{'Run time:':<18}{report.run_time}",
        f"{'Events dir:':<18}{report.events_dir}",
        f"{'Settling:':<18}{_settling_label(report.settling_threshold)}",
        f"{'Cull curve:':<18}{report.cull_curve_summary}",
        "--- Events ---",
    ]
    for row in report.events:
        line = (
            f"{row.date_str} | {row.animal} | images={row.images} | "
            f"would_cull={row.would_cull} | kept={row.kept} | {row.status}"
        )
        if not report.dry_run:
            # Apply mode carries the ACTUAL mutation counts (02-01).
            line += f" | renamed={row.renamed} | culled={row.culled}"
        lines.append(line)

    processed = sum(1 for r in report.events if r.status == "processed")
    skipped = sum(1 for r in report.events if r.status == "skipped-in-progress")
    errored = sum(1 for r in report.events if r.status == "error")
    culled = sum(r.would_cull for r in report.events if r.status == "processed")

    lines.append("--- Totals ---")
    totals = (
        f"Events processed: {processed} | "
        f"Events skipped (in-progress): {skipped} | "
        f"Images would be culled: {culled} | "
        f"Errors: {errored}"
    )
    if not report.dry_run:
        # Apply mode: actual renamed/culled totals across processed rows.
        renamed_total = sum(r.renamed for r in report.events if r.status == "processed")
        culled_total = sum(r.culled for r in report.events if r.status == "processed")
        totals += f" | Renamed: {renamed_total} | Culled: {culled_total}"
    lines.append(totals)
    lines.append("--- Errors ---")
    if report.errors:
        for err in report.errors:
            lines.append(str(err))
    else:
        lines.append("(none)")
    return "\n".join(lines)
