"""Pure event-grouping logic for MonitorApp — no Flask, no import-time side effects.

Extracted from MonitorApp/app.py (compactor Plan 01-01, decision D-01) so
external consumers (the compactor) can import the EXACT grouping algorithm —
same EVENT_GAP_SECONDS, same filename regex, same label normalization —
without pulling in the Flask dependency or its logging.basicConfig side
effect. MonitorApp/app.py re-exports every symbol defined here, so
`from MonitorApp.app import group_events` keeps working for existing
consumers and the MonitorAppweb test suite.

This module imports ONLY: re, os, datetime, pathlib.Path, and
MonitorApp.config. Keep it that way — it is the grouping seam (GROUP-01).
"""

import os
import re
from datetime import datetime
from pathlib import Path

from MonitorApp import config

# Maximum time gap (in seconds) between consecutive events to consider them
# part of the same animal visit. Events more than 2 minutes apart are treated
# as separate visits, even for the same animal.
#
# WHY 120 (quick 261212-pg5): the 192.168.1.116 detector deployment captures
# at a ~60s cadence (system.json force_fresh_interval_seconds: 60), so
# consecutive same-animal events sit right at the old 60s boundary and jitter
# pushes some pairs to 61s+, splitting one visit into 1-2 picture clusters
# (user report: Dec 11 cat events at 11:39/11:40/11:41pm). 120s gives 2x
# headroom for consecutive-minute events to group.
EVENT_GAP_SECONDS = 120

# --- Event enumeration regex patterns ---

EVENT_FILENAME_RE = re.compile(r"^(\d{8})_(\d{2})_(\d{2})_(\d{2})\s(.+?)\.jpg$")

# Known duplicate-capture label variants written by some detector deployments
# (e.g. a machine that records both "opossum" and "opossum_consensus" at the
# same timestamps). Interleaved variant labels break group_events' strict
# label-equality chaining, splitting one visit into many clusters.
#
# Design note: a known-suffix list is deliberately chosen over stripping ANY
# trailing suffix, because arbitrary suffix stripping could merge distinct
# animal families the detector may introduce later. Adding a future variant
# is one tuple append here.
ANIMAL_LABEL_VARIANT_SUFFIXES = ("_consensus",)


def normalize_animal_label(label):
    """Collapse known detector label variants to their base label.

    WHY: the detector deployment on some machines writes duplicate captures
    with a variant suffix (e.g. "opossum_consensus" alongside "opossum" at
    the same timestamps). group_events chains clusters only on strict label
    equality, so interleaved variant labels break every chain and one visit
    appears as many event_count=1 clusters. Normalizing at the single
    enumeration choke point makes grouping comparison, cluster display,
    /api/events JSON, and timeline filtering all see one consistent animal
    label, while genuinely different animals stay strictly separate.

    Only a KNOWN variant suffix (ANIMAL_LABEL_VARIANT_SUFFIXES) is stripped;
    any other label is returned unchanged. A label that IS exactly a suffix
    (e.g. "_consensus") is also returned unchanged — never stripped to empty.
    """
    lowered = label.lower()
    for suffix in ANIMAL_LABEL_VARIANT_SUFFIXES:
        if lowered.endswith(suffix) and len(label) > len(suffix):
            # Preserve the original case of the base label.
            return label[: -len(suffix)]
    return label


def enumerate_events():
    """Return list of event entries sorted newest-first.

    Each entry: {"name", "date_str", "timestamp", "datetime", "animal"}
    Returns empty list if EVENTS_DIR doesn't exist (no error).
    """
    base_path = Path(config.EVENTS_DIR)
    if not base_path.exists():
        return []
    entries = []
    for fname in os.listdir(base_path):
        m = EVENT_FILENAME_RE.match(fname)
        if not m:
            continue  # skip Arm Close.jpg, txt logs, etc.
        date_str, h, mi, s, animal = m.groups()
        ts = f"{date_str}_{h}{mi}{s}"
        dt = datetime.strptime(ts, "%Y%m%d_%H%M%S")
        entries.append({
            "name": fname,
            "date_str": date_str,
            "timestamp": ts,
            "datetime": dt,
            # Single normalization choke point: grouping comparison, cluster
            # display animal (_make_cluster), /api/events JSON, and timeline
            # filtering all see the base label. The raw filename remains
            # intact in entry["name"], so no information is lost.
            "animal": normalize_animal_label(animal),
        })
    entries.sort(key=lambda e: e["datetime"], reverse=True)
    return entries


def group_events(entries, with_members=False):
    """Group event entries into contiguous time clusters (order-agnostic).

    Entries may arrive in ANY order (enumerate_events returns newest-first;
    unit tests pass chronological), so this function sorts by datetime itself
    to guarantee non-negative forward gaps before clustering.

    Only consecutive events (in chronological order) that share the same
    date and animal type, and are within EVENT_GAP_SECONDS of each other,
    are grouped into a single cluster. Cross-day boundaries always break
    clusters.

    Returns list of cluster dicts with keys: id, start_ts, end_ts, animal,
    event_count, last_modified.

    with_members (additive, compactor Plan 01-01): when True, each returned
    cluster dict ALSO gains a "members" key — the cluster's entry dicts
    sorted chronologically by datetime. Default False preserves the existing
    return shape exactly (MonitorAppweb /api/events unaffected). The compactor
    uses this as its only route to per-event membership (no reimplementation).
    """
    if not entries:
        return []

    # Order-agnostic: entries may arrive newest-first (enumerate_events) or
    # chronological (unit tests). Sorting here guarantees forward gaps are
    # non-negative regardless of input order.
    sorted_entries = sorted(entries, key=lambda e: e["datetime"])

    clusters = []
    member_groups = []
    current_cluster = [sorted_entries[0]]

    for entry in sorted_entries[1:]:
        prev = current_cluster[-1]
        gap = (entry["datetime"] - prev["datetime"]).total_seconds()

        same_animal = entry["animal"] == prev["animal"]

        # Extract and compare the date portion (YYYYMMDD) explicitly.
        # The timestamp format is "YYYYMMDD_HHmmss", so [:8] always gives
        # the date string. Using explicit local variable names to avoid any
        # slicing confusion.
        entry_date = entry["timestamp"][:8]
        prev_date = prev["timestamp"][:8]
        same_date = entry_date == prev_date

        if same_animal and same_date and gap <= EVENT_GAP_SECONDS:
            current_cluster.append(entry)
        else:
            clusters.append(_make_cluster(current_cluster))
            member_groups.append(current_cluster)
            current_cluster = [entry]

    clusters.append(_make_cluster(current_cluster))
    member_groups.append(current_cluster)

    if with_members:
        for cluster, members in zip(clusters, member_groups):
            # current_cluster is already chronological (built from
            # sorted_entries); sorted() makes the contract explicit.
            cluster["members"] = sorted(members, key=lambda e: e["datetime"])

    return clusters


def _make_cluster(cluster):
    """Build a cluster dict from a list of event entries."""
    timestamps = [e["timestamp"] for e in cluster]
    earliest_ts = min(timestamps)
    latest_ts = max(timestamps)
    last_dt = max(e["datetime"] for e in cluster)
    return {
        "id": cluster[0]["date_str"],
        "start_ts": earliest_ts,
        "end_ts": latest_ts,
        "animal": cluster[0]["animal"],
        "event_count": len(cluster),
        "last_modified": last_dt.isoformat(),
    }