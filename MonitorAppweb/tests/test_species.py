"""Tests for species derivation — Phase 3 Task 1 (tracer).

D-03 regression suite: proves the species field is additive (WEB-01),
renamed events parse correctly (WEB-02), and grouping is untouched
(Phase 2 D-09: named events are their own clusters).

All tests use tempfile-based synthetic events directory -- no dependency
on actual AnimalDetector data.
"""

import os
import sys
import tempfile
from pathlib import Path

import pytest

# Ensure project root is on the path so `MonitorApp` package is importable
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture()
def app():
    """Create Flask application for testing."""
    from MonitorApp.app import app
    return app


@pytest.fixture()
def client(app):
    """Create a test client for the Flask app."""
    return app.test_client()


@pytest.fixture()
def tmp_events_dir(monkeypatch):
    """Create a temporary directory populated with synthetic event files.

    Writes:
    - Small valid JPEG header bytes to simulate event images
    Monkeypatches config.EVENTS_DIR at setup; cleans up on teardown.
    """
    td = tempfile.mkdtemp(prefix="monitorapp_events_")

    # Synthetic JPEG header bytes (>=200 bytes)
    jpeg_data = b"\xff\xd8\xff\xe0" + b"\x00" * 100

    # Tracer test events: one renamed cat event (two images 30s apart)
    # and one legacy opossum event
    event_names = [
        "20261212_23_39_00 cat (Mr Whiskers).jpg",  # renamed cat
        "20261212_23_39_30 cat (Mr Whiskers).jpg",  # +30s, same cluster
        "20261212_22_00_00 opossum.jpg",            # legacy opossum
    ]

    for n in event_names:
        (Path(td) / n).write_bytes(jpeg_data)

    # Monkeypatch config.EVENTS_DIR to point to this temp directory
    from MonitorApp import config as cfg
    monkeypatch.setattr(cfg, "EVENTS_DIR", td)

    yield td

    # teardown -- best-effort cleanup on Windows
    try:
        import shutil
        shutil.rmtree(td, ignore_errors=True)
    except Exception:
        pass


class TestExtractSpecies:
    """Pure unit tests for extract_species helper."""

    def test_legacy_label_unchanged(self):
        """Legacy labels without parenthesis return unchanged (WEB-01)."""
        from MonitorApp.species import extract_species
        assert extract_species("cat") == "cat"
        assert extract_species("opossum") == "opossum"
        assert extract_species("dog") == "dog"

    def test_renamed_label_extracts_species(self):
        """Renamed labels extract the species prefix."""
        from MonitorApp.species import extract_species
        assert extract_species("cat (Mr Whiskers)") == "cat"
        assert extract_species("cat (PUMPKIN)") == "cat"
        assert extract_species("opossum (No Name)") == "opossum"

    def test_case_preserved(self):
        """Case is preserved (D-10: display tolerates any casing)."""
        from MonitorApp.species import extract_species
        assert extract_species("CAT (WHISKERS)") == "CAT"
        assert extract_species("Cat (Mr Whiskers)") == "Cat"
        assert extract_species("cat (MR WHISKERS)") == "cat"

    def test_empty_string(self):
        """Empty string returns empty string."""
        from MonitorApp.species import extract_species
        assert extract_species("") == ""

    def test_empty_prefix_defensive_guard(self):
        """Label starting with parenthesis returns unchanged (defensive)."""
        from MonitorApp.species import extract_species
        # The compactor never produces this, but we guard against it
        assert extract_species("(MrWhiskers)") == "(MrWhiskers)"

    def test_double_space_collapsed(self):
        """Double space between species and parenthesis is stripped."""
        from MonitorApp.species import extract_species
        assert extract_species("cat  (x)") == "cat"

    def test_multiple_parens_splits_at_first(self):
        """Multiple parentheses: split at FIRST ( only."""
        from MonitorApp.species import extract_species
        assert extract_species("cat (name) (extra)") == "cat"
        assert extract_species("cat (a(b)c)") == "cat"

    def test_marker_labels(self):
        """Marker labels (UnNamed) and (No Name) parse correctly (D-11)."""
        from MonitorApp.species import extract_species
        assert extract_species("cat (UnNamed)") == "cat"
        assert extract_species("opossum (No Name)") == "opossum"


class TestSpeciesApiField:
    """Hermetic end-to-end tests for /api/events species field."""

    def test_renamed_event_has_species_field(self, client, tmp_events_dir):
        """Renamed event cluster exposes species field with correct value."""
        resp = client.get("/api/events")
        assert resp.status_code == 200
        data = resp.get_json()

        # Find clusters (entries with event_count key, not arm actions)
        clusters = [e for e in data if "event_count" in e]

        # Find the cat (Mr Whiskers) cluster
        whiskers_clusters = [c for c in clusters if c["animal"] == "cat (Mr Whiskers)"]
        assert len(whiskers_clusters) == 1, "Expected exactly one cat (Mr Whiskers) cluster"

        whiskers = whiskers_clusters[0]
        assert whiskers["species"] == "cat", "Species should be 'cat'"
        assert whiskers["animal"] == "cat (Mr Whiskers)", "Animal label must be byte-identical (WEB-01)"
        assert whiskers["event_count"] == 2, "Two images 30s apart should group into one cluster"

    def test_legacy_event_has_species_field(self, client, tmp_events_dir):
        """Legacy event cluster exposes species field matching animal (WEB-01)."""
        resp = client.get("/api/events")
        data = resp.get_json()

        clusters = [e for e in data if "event_count" in e]

        # Find the opossum cluster
        opossum_clusters = [c for c in clusters if c["animal"] == "opossum"]
        assert len(opossum_clusters) == 1, "Expected exactly one opossum cluster"

        opossum = opossum_clusters[0]
        assert opossum["species"] == "opossum", "Legacy species should match animal"
        assert opossum["animal"] == "opossum", "Animal label unchanged (WEB-01)"

    def test_empty_events_dir_returns_empty_list(self, client, monkeypatch):
        """Empty EVENTS_DIR returns empty list (existing guard unchanged)."""
        # Create an empty temp directory
        td = tempfile.mkdtemp(prefix="monitorapp_events_empty_")

        from MonitorApp import config as cfg
        monkeypatch.setattr(cfg, "EVENTS_DIR", td)

        resp = client.get("/api/events")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data == [], "Empty EVENTS_DIR should return empty list"

        # Cleanup
        try:
            import shutil
            shutil.rmtree(td, ignore_errors=True)
        except Exception:
            pass


class TestGroupingInvariant:
    """D-09 grouping invariant: species never leaks into grouping.

    Phase 2 D-09 (locked): named events are their own timeline clusters;
    grouping chains on strict full-label equality; NEVER strip the parenthetical
    in grouping. This test encodes that invariant — cat (Alpha) and cat (Beta)
    must never merge, even on the same date within the gap.
    """

    def test_named_events_never_merge(self, client, monkeypatch):
        """cat (Alpha) and cat (Beta) produce two separate clusters (D-09)."""
        # Create synthetic directory with two named cat events 60s apart
        td = tempfile.mkdtemp(prefix="monitorapp_events_invariant_")
        jpeg_data = b"\xff\xd8\xff\xe0" + b"\x00" * 100

        event_names = [
            "20261213_10_00_00 cat (Alpha).jpg",  # named cat Alpha
            "20261213_10_01_00 cat (Beta).jpg",   # named cat Beta, 60s later
            "20261213_10_02_00 cat.jpg",          # legacy cat, 60s later
        ]

        for n in event_names:
            (Path(td) / n).write_bytes(jpeg_data)

        from MonitorApp import config as cfg
        monkeypatch.setattr(cfg, "EVENTS_DIR", td)

        resp = client.get("/api/events")
        data = resp.get_json()
        clusters = [e for e in data if "event_count" in e]

        # D-09: strict full-label equality means three separate clusters
        assert len(clusters) == 3, f"Expected 3 clusters (Alpha, Beta, legacy cat), got {len(clusters)}"

        alpha = [c for c in clusters if c["animal"] == "cat (Alpha)"]
        beta = [c for c in clusters if c["animal"] == "cat (Beta)"]
        legacy = [c for c in clusters if c["animal"] == "cat"]

        assert len(alpha) == 1, "cat (Alpha) must be its own cluster"
        assert len(beta) == 1, "cat (Beta) must be its own cluster"
        assert len(legacy) == 1, "legacy cat must be its own cluster"

        # Cleanup
        try:
            import shutil
            shutil.rmtree(td, ignore_errors=True)
        except Exception:
            pass


class TestMarkerSurvival:
    """D-11 marker survival: (UnNamed) and (No Name) stay distinct.

    Phase 2 D-11 (locked): (UnNamed) marks a CAT whose identification failed;
    (No Name) marks a species that was never named (opossum and other non-cat
    events). The two strings stay distinct in filenames and docs.
    """

    def test_marker_labels_preserved(self, client, monkeypatch):
        """(UnNamed) and (No Name) markers survive normalization (D-11)."""
        # Create synthetic directory with marker events
        td = tempfile.mkdtemp(prefix="monitorapp_events_markers_")
        jpeg_data = b"\xff\xd8\xff\xe0" + b"\x00" * 100

        event_names = [
            "20261214_09_00_00 cat (UnNamed).jpg",      # cat failed identification
            "20261214_09_01_00 opossum (No Name).jpg",  # species never named
        ]

        for n in event_names:
            (Path(td) / n).write_bytes(jpeg_data)

        from MonitorApp import config as cfg
        monkeypatch.setattr(cfg, "EVENTS_DIR", td)

        resp = client.get("/api/events")
        data = resp.get_json()
        clusters = [e for e in data if "event_count" in e]

        # Find the two marker clusters
        unnamed = [c for c in clusters if c["animal"] == "cat (UnNamed)"]
        no_name = [c for c in clusters if c["animal"] == "opossum (No Name)"]

        assert len(unnamed) == 1, "cat (UnNamed) cluster must exist"
        assert len(no_name) == 1, "opossum (No Name) cluster must exist"

        # D-11: markers survive normalize_animal_label (parentheses preserved)
        assert unnamed[0]["animal"] == "cat (UnNamed)", "Marker must be byte-identical"
        assert no_name[0]["animal"] == "opossum (No Name)", "Marker must be byte-identical"

        # Species extraction works on markers
        assert unnamed[0]["species"] == "cat", "UnNamed marker species = cat"
        assert no_name[0]["species"] == "opossum", "No Name marker species = opossum"

        # D-11: the two markers are not conflated
        assert unnamed[0]["animal"] != no_name[0]["animal"], "Markers must stay distinct"

        # Cleanup
        try:
            import shutil
            shutil.rmtree(td, ignore_errors=True)
        except Exception:
            pass