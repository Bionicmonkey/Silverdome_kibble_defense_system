"""Event scanner — the compactor's ONLY route to per-event membership.

Uses MonitorAppweb's enumerator + grouper through the seam
(compactor.grouping) — zero reimplementation of grouping logic (GROUP-01).
The event gap, same-date rule, and label normalization are MonitorAppweb's,
imported not copied (GROUP-02/GROUP-03): no gap constant appears as a literal
in this module.
"""

from dataclasses import dataclass
from typing import List

from compactor.config import CompactorConfig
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
    in_progress: bool = False  # settling filter (SAFE-04) is Plan 01-02 scope


def scan_events(cfg: CompactorConfig) -> List[ScannedEvent]:
    """Scan the configured events dir; return clusters in stable report order.

    Pipeline (each step is MonitorAppweb's code via the seam — never
    reimplemented):
      1. set_events_dir(cfg.events_dir)  — CONF-01 seam assignment
      2. enumerate_events()               — MonitorAppweb's enumerator
      3. group_events(entries, with_members=True) — MonitorAppweb's grouper
      4. map cluster dicts -> ScannedEvent
      5. sort by (date_str, start_ts) for stable report order

    The settling filter (SAFE-04) is Plan 01-02 scope — NOT applied here.
    """
    set_events_dir(cfg.events_dir)
    entries = enumerate_events()
    clusters = group_events(entries, with_members=True)

    events: List[ScannedEvent] = []
    for cluster in clusters:
        members = cluster.get("members", [])
        events.append(
            ScannedEvent(
                date_str=cluster["id"],
                animal=cluster["animal"],
                members=members,
                start_ts=cluster["start_ts"],
                end_ts=cluster["end_ts"],
                event_count=cluster["event_count"],
            )
        )

    events.sort(key=lambda e: (e.date_str, e.start_ts))
    return events