"""Tests for per-cat icon resolution, serving, and the additive /api/events icon field.

Mirrors test_species.py: same sys.path insert, same app/client fixtures, same
tempfile-based synthetic events directory. No dependency on actual AnimalDetector
data. The pure helpers (extract_name / resolve_icon) are tested without Flask; the
route and the API field are tested through the test client.

Covers quick task 261219-ni6:
- extract_name / resolve_icon (pure)
- GET /icons/<file>.svg serving, incl. traversal + non-.svg 404s (T-QT-01)
- the additive "icon" field on /api/events cluster entries (T-QT-02)
"""

import sys
import tempfile
from pathlib import Path

import pytest

# Ensure project root is on the path so `MonitorApp` package is importable
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Test-local name->icon map (mirrors the shipped icon_map.json shape). Used for
# the pure resolve_icon tests and monkeypatched into app.py for the API test so
# the suite does not depend on the shipped config contents.
TEST_ICON_MAP = {
    "doge": "doge.svg",
    "pumpkin": "pumpkin.svg",
    "fluffy": "fluffy.svg",
    "earl gray": "earl-gray.svg",
}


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

    Writes synthetic JPEG-header event files covering the roster cats, an
    unnamed cat, and a non-cat species; monkeypatches config.EVENTS_DIR.
    """
    td = tempfile.mkdtemp(prefix="monitorapp_icons_events_")
    jpeg_data = b"\xff\xd8\xff\xe0" + b"\x00" * 100

    event_names = [
        "20261212_23_39_00 cat (FLUFFY).jpg",   # cluster start
        "20261212_23_39_30 cat (FLUFFY).jpg",   # +30s, same cluster
        "20261212_22_00_00 cat (EARL GRAY).jpg",
        "20261212_21_00_00 cat (UnNamed).jpg",
        "20261212_20_00_00 opossum (No Name).jpg",
    ]
    for n in event_names:
        (Path(td) / n).write_bytes(jpeg_data)

    from MonitorApp import config as cfg
    monkeypatch.setattr(cfg, "EVENTS_DIR", td)

    yield td

    try:
        import shutil
        shutil.rmtree(td, ignore_errors=True)
    except Exception:
        pass


class TestExtractName:
    """Pure unit tests for extract_name helper."""

    def test_named_labels(self):
        from MonitorApp.icons import extract_name
        assert extract_name("cat (FLUFFY)") == "FLUFFY"
        assert extract_name("cat (Mr Whiskers)") == "Mr Whiskers"
        assert extract_name("cat (EARL GRAY)") == "EARL GRAY"
        assert extract_name("cat (UnNamed)") == "UnNamed"
        assert extract_name("opossum (No Name)") == "No Name"

    def test_no_paren_returns_empty(self):
        from MonitorApp.icons import extract_name
        assert extract_name("cat") == ""
        assert extract_name("opossum") == ""
        assert extract_name("") == ""

    def test_leading_paren_defensive_guard(self):
        from MonitorApp.icons import extract_name
        assert extract_name("(MrWhiskers)") == ""

    def test_first_paren_only(self):
        from MonitorApp.icons import extract_name
        assert extract_name("cat (name) (extra)") == "name"


class TestResolveIcon:
    """Pure unit tests for resolve_icon against a test-local map."""

    def test_configured_roster_names(self):
        from MonitorApp.icons import resolve_icon
        assert resolve_icon("cat (FLUFFY)", TEST_ICON_MAP) == "fluffy.svg"
        assert resolve_icon("cat (EARL GRAY)", TEST_ICON_MAP) == "earl-gray.svg"
        assert resolve_icon("cat (DOGE)", TEST_ICON_MAP) == "doge.svg"
        assert resolve_icon("cat (PUMPKIN)", TEST_ICON_MAP) == "pumpkin.svg"

    def test_unnamed_and_legacy_cat_get_generic(self):
        from MonitorApp.icons import GENERIC_CAT_ICON, resolve_icon
        assert resolve_icon("cat (UnNamed)", TEST_ICON_MAP) == GENERIC_CAT_ICON
        assert resolve_icon("cat", TEST_ICON_MAP) == GENERIC_CAT_ICON

    def test_unknown_name_gets_generic(self):
        """A cat name not in the map (future cat) still gets the generic icon."""
        from MonitorApp.icons import GENERIC_CAT_ICON, resolve_icon
        assert resolve_icon("cat (MITZI)", TEST_ICON_MAP) == GENERIC_CAT_ICON

    def test_non_cat_species_returns_none(self):
        from MonitorApp.icons import resolve_icon
        assert resolve_icon("opossum (No Name)", TEST_ICON_MAP) is None
        assert resolve_icon("opossum", TEST_ICON_MAP) is None

    def test_empty_map_degrades_to_generic_for_cats(self):
        """A missing/corrupt config ({} ) must not crash; cats fall back generic."""
        from MonitorApp.icons import GENERIC_CAT_ICON, resolve_icon
        assert resolve_icon("cat (FLUFFY)", {}) == GENERIC_CAT_ICON
        assert resolve_icon("cat", {}) == GENERIC_CAT_ICON
        assert resolve_icon("opossum", {}) is None


class TestIconRoute:
    """GET /icons/<file>.svg serving + traversal / extension guards (T-QT-01)."""

    def test_serves_existing_svg(self, client):
        resp = client.get("/icons/doge.svg")
        assert resp.status_code == 200
        assert resp.content_type.startswith("image/svg+xml")

    def test_missing_svg_is_404(self, client):
        resp = client.get("/icons/does-not-exist.svg")
        assert resp.status_code == 404

    def test_non_svg_extension_is_404(self, client):
        """Correct dir, wrong extension: rejected by the .svg whitelist."""
        resp = client.get("/icons/app.py")
        assert resp.status_code == 404

    def test_traversal_is_404(self, client):
        """Path-traversal attempts must not escape the icons dir."""
        for bad in (
            "/icons/%2e%2e%2fapp.py",          # ../app.py (percent-encoded)
            "/icons/..%2f..%2fapp.py",         # ../../app.py
            "/icons/subdir/../../app.py",      # nested traversal
            "/icons/%2e%2e%2fMonitorApp%2ficon_map.json",  # .json, not .svg
        ):
            resp = client.get(bad)
            assert resp.status_code == 404, f"expected 404 for {bad}, got {resp.status_code}"


class TestIconApiField:
    """Hermetic end-to-end tests for the additive /api/events icon field (T-QT-02)."""

    def test_icon_field_per_cluster(self, client, tmp_events_dir, monkeypatch):
        import MonitorApp.app as app_module
        monkeypatch.setattr(app_module, "ICON_MAP", TEST_ICON_MAP)

        resp = client.get("/api/events")
        assert resp.status_code == 200
        data = resp.get_json()
        clusters = [e for e in data if "event_count" in e]

        by_animal = {c["animal"]: c for c in clusters}

        # FLUFFY -> its dedicated icon
        fluffy = by_animal["cat (FLUFFY)"]
        assert fluffy["icon"] == "/icons/fluffy.svg"
        assert fluffy["animal"] == "cat (FLUFFY)", "animal must be byte-identical (WEB-01)"
        assert fluffy["species"] == "cat"

        # EARL GRAY -> its dedicated icon (the two-gray-cat differentiator)
        earl = by_animal["cat (EARL GRAY)"]
        assert earl["icon"] == "/icons/earl-gray.svg"
        assert earl["animal"] == "cat (EARL GRAY)"
        assert earl["species"] == "cat"

        # Unnamed cat -> generic icon
        unnamed = by_animal["cat (UnNamed)"]
        assert unnamed["icon"] == "/icons/cat-generic.svg"
        assert unnamed["species"] == "cat"

        # Non-cat -> null (template opossum/emoji fallback handles it)
        opossum = by_animal["opossum (No Name)"]
        assert opossum.get("icon", None) is None
        assert opossum["species"] == "opossum"

        # The two gray cats must resolve to DIFFERENT icons (core complaint)
        assert fluffy["icon"] != earl["icon"]

    def test_icon_key_is_additive(self, client, tmp_events_dir, monkeypatch):
        """Adding 'icon' must not disturb the existing species/animal contract."""
        import MonitorApp.app as app_module
        monkeypatch.setattr(app_module, "ICON_MAP", TEST_ICON_MAP)

        resp = client.get("/api/events")
        data = resp.get_json()
        clusters = [e for e in data if "event_count" in e]
        assert clusters, "expected at least one cluster"

        for c in clusters:
            # existing keys still present and correct
            assert "animal" in c and "species" in c and "event_count" in c
            # icon is either a /icons/ URL or null - never something else
            assert c["icon"] is None or c["icon"].startswith("/icons/")


class TestIconMapImportSafety:
    """T-QT-02: a missing/corrupt icon_map.json must degrade to {} without raising.

    compactor/tests/test_seam.py and test_parity.py do `from MonitorApp.app import
    ...`, so an import-time config load that raises would break the compactor's
    seam and web startup. These tests point the loader at a bad directory (by
    monkeypatching the module __file__ it derives its path from) and assert the
    {} fallback.
    """

    def test_missing_config_returns_empty(self, monkeypatch, tmp_path):
        import MonitorApp.app as app_module
        fake_pkg = tmp_path / "MonitorApp"
        fake_pkg.mkdir()
        (fake_pkg / "app.py").write_text("", encoding="utf-8")  # no icon_map.json beside it
        monkeypatch.setattr(app_module, "__file__", str(fake_pkg / "app.py"))
        assert app_module._load_icon_map() == {}

    def test_corrupt_config_returns_empty(self, monkeypatch, tmp_path):
        import MonitorApp.app as app_module
        fake_pkg = tmp_path / "MonitorApp"
        fake_pkg.mkdir()
        (fake_pkg / "icon_map.json").write_text("{not valid json", encoding="utf-8")
        monkeypatch.setattr(app_module, "__file__", str(fake_pkg / "app.py"))
        assert app_module._load_icon_map() == {}

    def test_non_object_config_returns_empty(self, monkeypatch, tmp_path):
        import MonitorApp.app as app_module
        fake_pkg = tmp_path / "MonitorApp"
        fake_pkg.mkdir()
        (fake_pkg / "icon_map.json").write_text('["a","b"]', encoding="utf-8")
        monkeypatch.setattr(app_module, "__file__", str(fake_pkg / "app.py"))
        assert app_module._load_icon_map() == {}

    def test_shipped_config_loads_four_keys(self):
        """The real icon_map.json in the package loads with the roster keys."""
        import MonitorApp.app as app_module
        assert set(app_module.ICON_MAP) >= {"doge", "pumpkin", "fluffy", "earl gray"}