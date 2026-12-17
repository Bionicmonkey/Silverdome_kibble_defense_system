"""Pure distance-based keep-rate curve (CONF-03 / CULL contract).

select_kept() is PURE: no I/O, no logging, no MonitorApp import, no clock
reads, no mutation of inputs. Phase 2 wires deletion against this exact
contract — the semantics below are pinned, not incidental.

The event-gap cap post-pass (CULL-02: kept-image gaps never exceed the
MonitorAppweb event gap) and the CULL-05 boundary guards live in this module
as PURE functions (apply_gap_cap, guarded_kept). The gap is a PARAMETER — the
caller imports EVENT_GAP_SECONDS through the seam and passes it in — so this
module contains no gap constant of its own (GROUP-02).
"""

from datetime import datetime
from typing import List

from compactor.config import CullTier


def _tier_position(curve: List[CullTier], distance_seconds: int) -> int:
    """FIRST tier whose boundary covers the distance (inclusive on the
    keep-all side — PITFALLS M4). The validated curve always ends with a
    null (unbounded) tier, so a position always exists; the final-tier
    fallback is defensive only."""
    for position, tier in enumerate(curve):
        if tier.max_distance_seconds is None or distance_seconds <= tier.max_distance_seconds:
            return position
    return len(curve) - 1


def select_kept(timestamps: List[datetime], curve: List[CullTier]) -> List[int]:
    """Return the ascending list of KEPT indices into `timestamps` for ONE event.

    Contract (pinned — Phase 2 deletes against this):
      - `timestamps`: chronologically-sorted datetime objects for one event.
      - `curve`: CullTier list, max_distance_seconds strictly ascending,
        last tier null (unbounded) — validated by compactor.config.
      - t_first = timestamps[0], t_last = timestamps[-1]; for each i:
        distance_i = min(|t_i - t_first|, |t_i - t_last|) in whole seconds.
      - tier assignment: FIRST tier where max_distance_seconds is None or
        distance_i <= max_distance_seconds (inclusive keep-all side).
      - keep_every == 1 => keep every image in that tier; keep_every == N =>
        keep band-relative positions 0, N, 2N, ... over the time-sorted
        subsequence of that tier (deterministic stride).
      - Boundary images (first and last of the event) have distance 0 =>
        first (keep-all) tier => always kept (CULL-05 boundary protection
        is emergent; Phase 2 owns the explicit guard).
      - Single-image event: first == last, distance 0, kept -> [0].
      - Empty event -> [].
    """
    if not timestamps:
        return []

    t_first = timestamps[0]
    t_last = timestamps[-1]

    # Group input indices by tier. Input is chronological, so each tier's
    # index list is already time-sorted; dict preserves first-seen order.
    tier_indices: dict = {}
    for i, t in enumerate(timestamps):
        distance = int(min(abs((t - t_first).total_seconds()),
                          abs((t - t_last).total_seconds())))
        position = _tier_position(curve, distance)
        tier_indices.setdefault(position, []).append(i)

    kept: List[int] = []
    for position in sorted(tier_indices):
        members = tier_indices[position]
        keep_every = curve[position].keep_every
        if keep_every <= 1:
            kept.extend(members)
        else:
            # Deterministic stride over the tier's time-sorted subsequence:
            # band-relative positions 0, N, 2N, ...
            kept.extend(members[j] for j in range(0, len(members), keep_every))

    return sorted(kept)


def apply_gap_cap(timestamps: List[datetime], kept_idx: List[int], gap) -> List[int]:
    """CULL-02 post-pass: cap consecutive kept-image gaps at `gap` seconds.

    PURE: no I/O, no logging, no mutation of inputs. `gap` is the imported
    EVENT_GAP_SECONDS — the caller passes it through the seam; this module
    holds no gap constant of its own (GROUP-02).

    Contract (pinned):
      - `timestamps`: chronologically-sorted datetimes for ONE event.
      - `kept_idx`: kept indices (from select_kept); order/duplicates ignored.
      - Wherever a consecutive KEPT gap is STRICTLY greater than `gap`, fill
        the entire source-index span between the two kept indices. Filling the
        full span is the minimal construction that guarantees the invariant:
        every consecutive kept gap then equals a source gap (<= gap, because
        group_events chained the event into one cluster).
      - A kept gap EXACTLY equal to `gap` is left alone (strictly-greater test).
      - Empty input -> []; single-element input -> that element; two-element
        input -> both (no span to fill).
      - Idempotent: applying it twice equals applying it once.
    """
    kept = sorted(set(kept_idx))
    if len(kept) < 2:
        return kept
    result = list(kept)
    changed = True
    while changed:
        changed = False
        new = [result[0]]
        for k in range(1, len(result)):
            i, j = result[k - 1], result[k]
            gap_s = (timestamps[j] - timestamps[i]).total_seconds()
            if gap_s > gap and j > i + 1:
                new.extend(range(i + 1, j))  # fill the culled span
                changed = True
            new.append(j)
        result = sorted(set(new))
    return result


def guarded_kept(timestamps: List[datetime], kept_idx: List[int]) -> List[int]:
    """CULL-05 explicit guards: never delete an event's only image or boundaries.

    PURE: no I/O, no logging, no mutation of inputs. Index arithmetic only —
    no distance arithmetic, so no precision surface.

    Contract (pinned):
      - Empty input -> [].
      - Single-image event -> [0] (its only image is always kept).
      - Otherwise index 0 (first) and index len(timestamps)-1 (last) are
        ALWAYS present in the output, in addition to kept_idx.
      - The guard is index arithmetic; it does not depend on the curve.
    """
    if not timestamps:
        return []
    if len(timestamps) == 1:
        return [0]
    kept = set(kept_idx)
    kept.add(0)  # first (boundary)
    kept.add(len(timestamps) - 1)  # last (boundary)
    return sorted(kept)