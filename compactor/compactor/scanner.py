"""Event scanner — the compactor's ONLY route to per-event membership.

Uses MonitorAppweb's enumerator + grouper through the seam
(compactor.grouping) — zero reimplementation of grouping logic (GROUP-01).
The event gap, same-date rule, and label normalization are MonitorAppweb's,
imported not copied (GROUP-02/GROUP-03): no gap constant appears as a literal
in this module.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import List

from compactor.config import CompactorConfig, effective_settling_threshold
from compactor.grouping import enumerate_events, group_events, set_events_dir


@dataclass
class ScannedEvent:
    """One event cluster exactly as MonitorAppweb's grouper sees it.

    members are the cluster's entry dicts in chronological order (attached by
    group_events(with_members=True)); animal is the NORMALIZED label (the
    enumeration choke point guarantees variant suffixes are collapsed).
    """

    date_str: str
    animal: str
    members: list
    start_ts: str
    end_ts: str
    event_count: int
    in_progress: bool = False  # settling filter (SAFE-04) — set by scan_events


def is_settled(
    event: ScannedEvent, run_time: datetime, threshold_seconds: int
) -> bool:
    """SAFE-04 / D-06: True when the event's NEWEST image is at least
    threshold_seconds old at run_time (settled -> process).

    False (in-progress -> skip) when strictly younger. The age is measured
    from the filename-derived member datetimes — the same clock MonitorAppweb's
    grouper uses — compared against a single run_time captured once per run
    (deterministic within a run). Boundary: age == threshold is SETTLED (skip
    only when strictly younger).
    """
    newest = max(m["datetime"] for m in event.members)
    age_seconds = (run_time - newest).total_seconds()
    return age_seconds >= threshold_seconds


def scan_events(cfg: CompactorConfig, run_time: datetime) -> List[ScannedEvent]:
    """Scan the configured events dir; return clusters in stable report order.

    Pipeline (each step is MonitorAppweb's code via the seam — never
    reimplemented):
      1. set_events_dir(cfg.events_dir)  — CONF-01 seam assignment
      2. enumerate_events()               — MonitorAppweb's enumerator
      3. group_events(entries, with_members=True) — MonitorAppweb's grouper
      4. map cluster dicts -> ScannedEvent, flag in_progress (SAFE-04)
      5. sort by (date_str, start_ts) for stable report order

    The settling filter (SAFE-04, D-06/D-07) flags events whose newest image
    is younger than effective_settling_threshold(cfg) as in_progress. Skipped
    events are STILL returned (the report shows them as skipped — SAFE-04
    visibility), not dropped.
    """
    set_events_dir(cfg.events_dir)
    entries = enumerate_events()
    clusters = group_events(entries, with_members=True)

    threshold = effective_settling_threshold(cfg)

    events: List[ScannedEvent] = []
    for cluster in clusters:
        members = cluster.get("members", [])
        ev = ScannedEvent(
            date_str=cluster["id"],
            animal=cluster["animal"],
            members=members,
            start_ts=cluster["start_ts"],
            end_ts=cluster["end_ts"],
            event_count=cluster["event_count"],
        )
        ev.in_progress = not is_settled(ev, run_time, threshold)
        events.append(ev)

    events.sort(key=lambda e: (e.date_str, e.start_ts))
    return events