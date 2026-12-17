"""Pure curve contract tests for compactor.cull.select_kept (CONF-03).

The semantics pinned here are the contract Phase 2 deletes against:
  - tier boundaries are INCLUSIVE on the keep-all side (distance == max ->
    that tier, not the next one)
  - keep_every == N strides band-relative positions 0, N, 2N, ...
  - boundary images (first/last of an event) are always kept
  - single-image event -> [0]; empty event -> []
  - deterministic: same input -> same output
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))

from compactor.config import CullTier
from compactor.cull import select_kept

BASE = datetime(2026, 12, 4, 22, 45, 0)


def make_curve():
    """The shipped 4-tier curve shape (compactor.json)."""
    return [
        CullTier(60, 1),
        CullTier(240, 4),
        CullTier(480, 6),
        CullTier(None, 10),
    ]


def ts(offset_seconds):
    return BASE + timedelta(seconds=offset_seconds)


class TestTierBoundaryInclusivity:
    """Distance exactly at a tier boundary lands in THAT tier (inclusive)."""

    # Span 480s: offsets 0, 60, 61, 120, 180, 240, 480.
    # distance(offset) = min(offset, 480 - offset):
    #   0 -> 0 (tier 0), 60 -> 60 (tier 0, INCLUSIVE), 61 -> 61 (tier 1),
    #   120 -> 120 (tier 1), 180 -> 180 (tier 1), 240 -> 240 (tier 1, INCLUSIVE),
    #   480 -> 0 (tier 0).
    OFFSETS = [0, 60, 61, 120, 180, 240, 480]

    def _kept(self):
        return select_kept([ts(o) for o in self.OFFSETS], make_curve())

    def test_distance_exactly_60_is_keep_all_tier(self):
        """distance == 60 -> tier 0 (keep_every=1) -> kept regardless of stride."""
        kept = self._kept()
        # Index 1 is offset 60 (distance exactly 60). If the boundary were
        # exclusive it would fall into the every-4th tier and could be culled.
        assert 1 in kept, "distance exactly 60 must land in the keep-all tier"
        # Tier 0 members are offsets 0, 60, 480 -> indices 0, 1, 6, all kept.
        assert kept == [0, 1, 2, 6]

    def test_distance_exactly_240_is_every_4th_tier(self):
        """distance == 240 -> tier 1 (keep_every=4) -> subject to the stride.

        The tier-1 band is offsets 61, 120, 180, 240 (indices 2, 3, 4, 5).
        Stride keeps band position 0 (index 2) only; the distance-240 image
        sits at band position 3 and MUST be culled — proving it is in the
        stride tier, not the keep-all tier.
        """
        kept = self._kept()
        assert 5 not in kept, "distance exactly 240 must land in the every-4th tier"
        assert 2 in kept, "band position 0 of the stride tier is always kept"


class TestStrideDeterminism:
    def test_same_input_same_output(self):
        timestamps = [ts(6 * i) for i in range(48)]
        curve = make_curve()
        first = select_kept(timestamps, curve)
        second = select_kept(timestamps, curve)
        assert first == second

    def test_kept_indices_ascending_and_boundaries_kept(self):
        timestamps = [ts(6 * i) for i in range(48)]
        kept = select_kept(timestamps, make_curve())
        assert kept == sorted(kept)
        assert kept[0] == 0, "first image (distance 0) always kept"
        assert kept[-1] == len(timestamps) - 1, "last image (distance 0) always kept"

    def test_median_span_event_counts(self):
        """4.7-min span (PROJECT.md median) at ~6s cadence -> 48 images.

        distance_i = min(6i, 282 - 6i):
          tier 0 (d <= 60):  i in [0..10] and [37..47] -> 22 images, all kept
          tier 1 (60 < d <= 240): i in [11..36] -> 26 images, stride 4 keeps
            band positions 0,4,8,12,16,20,24 -> 7 kept, 19 culled
          tiers 2/3: empty (span too short for d > 240)
        Expected: 29 kept, 19 culled.
        """
        timestamps = [ts(6 * i) for i in range(48)]
        kept = select_kept(timestamps, make_curve())
        assert len(kept) == 29
        assert len(timestamps) - len(kept) == 19


class TestEdgeCases:
    def test_single_image_event(self):
        assert select_kept([ts(0)], make_curve()) == [0]

    def test_empty_event(self):
        assert select_kept([], make_curve()) == []

    def test_two_images_both_kept(self):
        # Both are boundaries (distance 0) -> keep-all tier.
        assert select_kept([ts(0), ts(300)], make_curve()) == [0, 1]