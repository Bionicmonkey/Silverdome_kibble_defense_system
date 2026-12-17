"""Parity test suite — the phase's headline proof (success criterion 2).

Three parity layers, per Plan 01-03 Task 2:

1. STRUCTURAL (GROUP-01/02/03 by identity): the web app and the compactor
   share the SAME function objects — parity by construction, proven.
2. SYNTHETIC (exact cluster match): compactor scan_events output equals
   MonitorAppweb group_events output EXACTLY (same count, same order, same
   values) on a synthetic burst that includes an opossum_consensus variant
   file to exercise GROUP-03 chaining.
3. REAL-DATA (the headline proof, skipif the folder is absent): every image
   in the real events folder belongs to exactly one cluster, and the web
   app's own /api/events output is a subset of the compactor's clusters.

The web app is the ORACLE: the compactor's clusters must match MonitorAppweb's
timeline — never the other way around.

Conventions mirror tests/test_seam.py: project root on sys.path, tempfile
synthetic fixtures, monkeypatch for config.EVENTS_DIR.
"""

import sys
import tempfile
from pathlib import Path

import pytest

# Same bootstrap convention as test_seam.py / test_config.py: compactor
# project root on sys.path, and — before the editable install exists — the
# sibling MonitorAppweb source tree too.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))


class TestStructuralIdentity:
    """GROUP-01/02/03 by identity: the web app and the compactor share the
    SAME function objects — parity by construction, proven."""

    def test_app_reexports_grouping_by_identity(self):
        """MonitorApp.app re-exports MonitorApp.grouping's objects (not copies)."""
        from MonitorApp.app import group_events as app_ge
        from MonitorApp.app import enumerate_events as app_ee
        from MonitorApp.app import normalize_animal_label as app_nl
        from MonitorApp.app import EVENT_GAP_SECONDS as app_gap

        from MonitorApp.grouping import group_events as g_ge
        from MonitorApp.grouping import enumerate_events as g_ee
        from MonitorApp.grouping import normalize_animal_label as g_nl
        from MonitorApp.grouping import EVENT_GAP_SECONDS as g_gap

        assert app_ge is g_ge, "app.group_events must BE grouping.group_events"
        assert app_ee is g_ee, "app.enumerate_events must BE grouping.enumerate_events"
        assert app_nl is g_nl, "app.normalize_animal_label must BE grouping's"
        assert app_gap == g_gap

    def test_compactor_seam_shares_objects_with_monitorapp(self):
        """The compactor's seam IS MonitorApp.grouping — same objects.

        GROUP-01: group_events/enumerate_events are the web app's functions.
        GROUP-02: the compactor's gap IS the web app's constant (same object).
        GROUP-03: the compactor's normalizer IS the web app's normalizer.
        """
        import MonitorApp.grouping as mg
        import compactor.grouping as cg

        assert cg.group_events is mg.group_events
        assert cg.enumerate_events is mg.enumerate_events
        assert cg.normalize_animal_label is mg.normalize_animal_label
        assert cg.EVENT_GAP_SECONDS is mg.EVENT_GAP_SECONDS
        assert cg.EVENT_FILENAME_RE is mg.EVENT_FILENAME_RE


def _make_cfg(events_dir):
    """A minimal valid CompactorConfig for parity scans (curve mirrors the
    shipped compactor.json)."""
    from compactor.config import CullTier, CompactorConfig

    return CompactorConfig(
        events_dir=str(events_dir),
        settling_threshold_seconds=None,
        cull_curve=[
            CullTier(60, 1),
            CullTier(240, 4),
            CullTier(480, 6),
            CullTier(None, 10),
        ],
        probe_count=3,
        ollama_endpoint="http://127.0.0.1:11434",
        ollama_model="qwencritter25",
        ollama_timeout_seconds=120,
        ollama_keep_alive="5m",
        ollama_num_ctx=None,
    )


class TestSyntheticParity:
    """SYNTHETIC layer: compactor scan == MonitorAppweb group_events EXACTLY.

    Burst mirrors the MonitorAppweb tests/test_events.py conventions (opossum
    x3 within the gap, cat x2, next-day dog) PLUS an opossum_consensus
    variant file to exercise GROUP-03 chaining.
    """

    @pytest.fixture()
    def synthetic_events_dir(self):
        td = tempfile.mkdtemp(prefix="compactor_parity_synth_")
        jpeg_data = b"\xff\xd8\xff\xe0" + b"\x00" * 100  # valid JPEG SOI + padding

        event_names = [
            "20261112_04_58_46 opossum.jpg",            # t=04:58:46
            "20261112_04_58_52 opossum_consensus.jpg",  # +6s, GROUP-03 variant -> chains
            "20261112_04_59_10 opossum.jpg",            # +24s -> same cluster
            "20261112_04_59_40 opossum.jpg",            # +30s -> same cluster
            "20261112_06_10_00 cat.jpg",               # animal change -> new cluster
            "20261112_06_11_15 cat.jpg",               # +75s -> same cat cluster
            "20261113_08_00_00 dog.jpg",               # next day -> own cluster
        ]
        for n in event_names:
            (Path(td) / n).write_bytes(jpeg_data)

        yield td

        import shutil
        shutil.rmtree(td, ignore_errors=True)

    def test_compactor_clusters_exactly_equal_web_app_clusters(
        self, synthetic_events_dir, monkeypatch
    ):
        """The two cluster lists are EXACTLY equal: same count, same order,
        same (start_ts, end_ts, animal, event_count) values."""
        from datetime import datetime

        from MonitorApp import config as monitor_config
        from MonitorApp.grouping import enumerate_events as web_enumerate
        from MonitorApp.grouping import group_events as web_group
        from compactor.grouping import set_events_dir
        from compactor.scanner import scan_events

        td = synthetic_events_dir
        set_events_dir(td)
        monkeypatch.setattr(monitor_config, "EVENTS_DIR", td)

        # Synthetic events are from 2026-11-12/13 — long settled at run time.
        scanned = scan_events(_make_cfg(td), datetime.now())
        web_clusters = web_group(web_enumerate())

        def scan_key(ev):
            return (ev.start_ts, ev.end_ts, ev.animal, ev.event_count)

        def web_key(c):
            return (c["start_ts"], c["end_ts"], c["animal"], c["event_count"])

        scan_keys = [scan_key(e) for e in scanned]
        web_keys = [web_key(c) for c in web_clusters]
        assert scan_keys == web_keys, (
            "compactor scan must EXACTLY equal MonitorAppweb's grouper output "
            f"(compactor={scan_keys} web={web_keys})"
        )

        # Expected clustering: opossum x4 (3 base + 1 variant, all within the
        # gap), cat x2, dog x1 — three clusters.
        assert len(scanned) == 3
        opossum = next(e for e in scanned if e.animal == "opossum")
        assert opossum.event_count == 4, (
            "GROUP-03: the opossum_consensus variant must chain with the base label"
        )
        assert opossum.start_ts == "20261112_045846"
        assert opossum.end_ts == "20261112_045940"


REAL_EVENTS = Path(r"C:/AnimalDetectorRoot/events")


@pytest.mark.skipif(not REAL_EVENTS.exists(), reason="real events folder not present")
class TestRealDataParity:
    """REAL-DATA layer — the headline proof (success criterion 2).

    The web app is the ORACLE: the compactor's clusters must match
    MonitorAppweb's own /api/events output on the real corpus. Skipped only
    when the real events folder is absent (it is present on this machine,
    per D-04 — the gate requires these tests to RUN, not skip).
    """

    def test_every_real_image_belongs_to_exactly_one_cluster(self):
        """sum of cluster event_count == count of EVENT_FILENAME_RE-matching
        files in the real folder — no fragmentation, no loss."""
        from datetime import datetime

        from MonitorApp.grouping import EVENT_FILENAME_RE
        from compactor.scanner import scan_events

        scanned = scan_events(_make_cfg(REAL_EVENTS), datetime.now())
        total = sum(e.event_count for e in scanned)
        file_count = sum(
            1 for p in REAL_EVENTS.iterdir() if EVENT_FILENAME_RE.match(p.name)
        )
        assert total == file_count, (
            f"every event image must belong to exactly one cluster: "
            f"sum(event_count)={total} but {file_count} files match the regex"
        )
        print(f"REAL-DATA parity: {len(scanned)} clusters, {total} images "
              f"(regex file count {file_count})")

    def test_api_events_clusters_are_subset_of_compactor_clusters(self, monkeypatch):
        """Every /api/events cluster appears in the compactor's cluster set,
        and the compactor's cluster count >= the API's returned count (the
        API's 50-entry cap can only truncate)."""
        from datetime import datetime

        from MonitorApp import config as monitor_config
        from MonitorApp.app import app
        from compactor.scanner import scan_events

        monkeypatch.setattr(monitor_config, "EVENTS_DIR", REAL_EVENTS)

        scanned = scan_events(_make_cfg(REAL_EVENTS), datetime.now())
        compactor_set = {(e.date_str, e.animal, e.event_count) for e in scanned}

        client = app.test_client()
        resp = client.get("/api/events")
        assert resp.status_code == 200
        data = resp.get_json()
        assert isinstance(data, list)

        # Filter out arm-action entries (those with "type": "arm"); cluster
        # entries carry no "type" key.
        api_clusters = [e for e in data if e.get("type") != "arm"]
        api_set = {(e["id"], e["animal"], e["event_count"]) for e in api_clusters}

        assert api_set <= compactor_set, (
            "every /api/events cluster must appear in the compactor's cluster set"
        )
        assert len(scanned) >= len(api_clusters), (
            "the API's 50-entry cap can only truncate — the compactor sees all"
        )
        print(f"REAL-DATA parity: compactor clusters={len(scanned)}, "
              f"api returned clusters={len(api_clusters)} (cap 50)")