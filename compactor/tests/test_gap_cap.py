"""Pure cull-contract tests for the Phase 02 gap cap and CULL-05 guards.

CULL-02 (compactor.cull.apply_gap_cap): the cap fills the source-index span
wherever a consecutive kept gap is STRICTLY greater than the event gap, so the
compactor never fragments the event clusters the web app shows. The invariant
pinned here is that every consecutive kept gap is <= the IMPORTED
EVENT_GAP_SECONDS — never a literal (GROUP-02).

CULL-05 (compactor.cull.guarded_kept): an event's only image and its boundary
images are never deleted. The guard is pure index arithmetic — it takes no
curve, so it cannot depend on one.

Conventions mirror test_cull.py: project root on sys.path, fixed-clock BASE,
ts() helper, class-per-concern with docstrings naming the requirement.
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))

from compactor.cull import apply_gap_cap, guarded_kept
from compactor.grouping import EVENT_GAP_SECONDS

BASE = datetime(2026, 12, 4, 22, 45, 0)
CADENCE = 6  # fast-cadence spacing (seconds) between synthetic images


def ts(offset_seconds):
    return BASE + timedelta(seconds=offset_seconds)


def gaps(kept, timestamps):
    """Consecutive kept time gaps (seconds) for an ascending kept-index list."""
    return [(timestamps[b] - timestamps[a]).total_seconds()
            for a, b in zip(kept, kept[1:])]


class TestGapCapCull02:
    """CULL-02: the gap cap keeps every consecutive kept gap within the gap."""

    def test_slow_cadence_region_gaps_capped(self):
        """A slow-cadence region produces kept gaps exceeding the imported gap
        before the cap and zero exceeding gaps after it."""
        # Fast-cadence head (6s spacing) around a slow-cadence middle (half the
        # imported gap spacing) — the slow region is what would fragment the
        # web app's clusters if a culled span is left unfilled.
        offsets = [CADENCE * i for i in range(10)]  # 0 .. 9*CADENCE, fast
        slow_step = EVENT_GAP_SECONDS // 2
        offsets += [offsets[-1] + slow_step * k for k in range(1, 6)]
        timestamps = [ts(o) for o in offsets]

        # A kept set that culls the whole interior: the two surviving boundary
        # images are far apart in time — an exceeding gap BEFORE the cap.
        kept_before = [0, len(offsets) - 1]
        assert any(g > EVENT_GAP_SECONDS for g in gaps(kept_before, timestamps)), (
            "test setup must produce an exceeding gap before the cap"
        )

        kept_after = apply_gap_cap(timestamps, kept_before, EVENT_GAP_SECONDS)
        # AFTER the cap: no consecutive kept gap exceeds the imported gap.
        assert all(g <= EVENT_GAP_SECONDS for g in gaps(kept_after, timestamps)), (
            "every consecutive kept gap must be <= EVENT_GAP_SECONDS (CULL-02)"
        )
        # The interior span was filled (kept is now the dense 0..n-1 range).
        assert kept_after == list(range(len(offsets)))

    def test_invariant_holds_for_stride_cull(self):
        """A stride-culled kept set (every Nth) also satisfies the invariant."""
        timestamps = [ts(CADENCE * i) for i in range(60)]
        kept_before = list(range(0, 60, 7))  # every 7th image
        kept_after = apply_gap_cap(timestamps, kept_before, EVENT_GAP_SECONDS)
        assert all(g <= EVENT_GAP_SECONDS for g in gaps(kept_after, timestamps))

    def test_idempotent(self):
        """Applying the cap twice equals applying it once."""
        timestamps = [ts(CADENCE * i) for i in range(40)]
        kept = [0, 30]
        once = apply_gap_cap(timestamps, kept, EVENT_GAP_SECONDS)
        twice = apply_gap_cap(timestamps, once, EVENT_GAP_SECONDS)
        assert once == twice

    def test_gap_exactly_equal_is_left_alone(self):
        """A kept gap EXACTLY equal to the imported gap is not filled (strict >)."""
        k = EVENT_GAP_SECONDS // CADENCE
        assert k * CADENCE == EVENT_GAP_SECONDS, (
            "test assumes the imported gap is an exact multiple of the cadence"
        )
        timestamps = [ts(CADENCE * i) for i in range(k + 1)]
        kept = [0, k]
        assert (timestamps[k] - timestamps[0]).total_seconds() == EVENT_GAP_SECONDS
        # The culled interior is NOT filled — the boundary is inclusive.
        assert apply_gap_cap(timestamps, kept, EVENT_GAP_SECONDS) == [0, k]

    def test_empty_returns_empty(self):
        assert apply_gap_cap([], [], EVENT_GAP_SECONDS) == []

    def test_single_element_returns_it(self):
        assert apply_gap_cap([ts(0)], [0], EVENT_GAP_SECONDS) == [0]

    def test_two_elements_returns_both(self):
        timestamps = [ts(0), ts(CADENCE)]
        assert apply_gap_cap(timestamps, [0, 1], EVENT_GAP_SECONDS) == [0, 1]


class TestCull05Guards:
    """CULL-05: guarded_kept never deletes an event's only image or boundaries."""

    def test_single_image_keeps_only_image(self):
        assert guarded_kept([ts(0)], []) == [0]

    def test_first_and_last_always_present(self):
        timestamps = [ts(CADENCE * i) for i in range(48)]
        kept = guarded_kept(timestamps, [5, 10, 20])
        assert 0 in kept, "first index always kept"
        assert len(timestamps) - 1 in kept, "last index always kept"
        assert kept == sorted(kept)

    def test_empty_returns_empty(self):
        assert guarded_kept([], []) == []

    def test_index_arithmetic_not_curve_dependent(self):
        """guarded_kept takes no curve — it is pure index arithmetic.

        The same kept_idx input yields the same output regardless of any curve,
        and the guard adds exactly the boundaries (0 and len-1) to the input.
        """
        timestamps = [ts(CADENCE * i) for i in range(10)]
        first = guarded_kept(timestamps, [3])
        second = guarded_kept(timestamps, [3])
        assert first == second
        assert first == [0, 3, 9], "guard adds first (0) and last (len-1) indices"
