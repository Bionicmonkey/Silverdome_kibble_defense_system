"""MonitorApp - Flask application for feeder dashboard."""

import json
import logging
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, Response, abort, jsonify, render_template, send_file
from werkzeug.utils import safe_join

from MonitorApp import config
# Re-export: grouping logic moved verbatim to MonitorApp.grouping (compactor
# Plan 01-01, D-01) so the compactor can import the EXACT algorithm without
# Flask. These names stay importable from MonitorApp.app for backward compat
# (MonitorAppweb tests, any external consumer).
from MonitorApp.grouping import (  # noqa: F401
    EVENT_GAP_SECONDS,
    EVENT_FILENAME_RE,
    ANIMAL_LABEL_VARIANT_SUFFIXES,
    normalize_animal_label,
    enumerate_events,
    group_events,
    _make_cluster,
)
# Species derivation: pure helper, server-side source of truth (D-02).
# Additive field on /api/events cluster entries; grouping and display identity
# remain the full label (D-01, Phase 2 D-09).
from MonitorApp.species import extract_species
# Icon resolution: pure helper (icons.py). GENERIC_CAT_ICON is re-exported here
# for consumers/tests, mirroring the backward-compat re-export pattern used for
# the grouping names above; resolve_icon is the live consumer in api_events.
from MonitorApp.icons import GENERIC_CAT_ICON, resolve_icon  # noqa: F401

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Minimum JPEG file size in bytes (valid JPEG must be at least this large).
MIN_JPEG_SIZE = 68

# Number of times to retry reading a potentially-partial snapshot on slower hardware.
SNAPSHOT_RETRY_COUNT = 10

# Delay between retries — increased for slower Raspberry Pi / Linux deployments.
SNAPSHOT_RETRY_DELAY_MS = 250


def _read_image_with_retry(path, count, delay_ms):
    """Read an image file with retry-on-lock and stability logic.

    On slower hardware (e.g. Raspberry Pi), the detector may still be writing
    to temp.jpg when this is called. We check for a stable file size and valid
    JPEG SOI marker before returning data, preventing torn / partial frames.

    Returns the raw bytes on success, or None if all retries are exhausted.
    """
    last_size = -1
    for attempt in range(1, count + 1):
        try:
            file_size = path.stat().st_size
            if file_size < MIN_JPEG_SIZE:
                logger.debug(
                    "Snapshot attempt %d/%d: file too small (%d bytes); retrying",
                    attempt, count, file_size,
                )
                remaining = count - attempt
                if remaining > 0:
                    time.sleep(delay_ms / 1000.0)
                last_size = -1  # don't match against partial size
                continue

            # Check for stable file size — detector is likely still writing
            if file_size == last_size:
                # Size stable on consecutive check; read and validate JPEG header
                data = path.read_bytes()
                if len(data) >= 2 and data[0] == 0xFF and data[1] == 0xD8:
                    return data
                logger.warning(
                    "Snapshot attempt %d/%d: valid size but no JPEG SOI; retrying",
                    attempt, count,
                )
            else:
                logger.debug("Snapshot size changed (%d -> %d bytes); waiting", last_size, file_size)

            last_size = file_size
            remaining = count - attempt
            if remaining > 0:
                time.sleep(delay_ms / 1000.0)
        except (PermissionError, OSError) as exc:
            remaining = count - attempt
            logger.warning(
                "Snapshot read attempt %d/%d failed (%s); %s retry(s) left",
                attempt, count, exc, remaining,
            )
            if remaining > 0:
                time.sleep(delay_ms / 1000.0)
    logger.error("Snapshot read failed after %d attempts: %s", count, path)
    return None


def _read_state_with_retry(path):
    """Read the state file with a single retry on lock.

    Returns stripped text content or an empty string on failure.
    """
    try:
        return path.read_text(encoding="utf-8").strip()
    except (PermissionError, OSError):
        logger.warning("State file read failed; retrying after 100ms")
        time.sleep(0.1)
        try:
            return path.read_text(encoding="utf-8").strip()
        except (PermissionError, OSError):
            return ""


# --- Event enumeration regex patterns ---
# (EVENT_FILENAME_RE and the grouping logic moved to MonitorApp.grouping —
# compactor Plan 01-01, D-01; re-exported at the top of this module.)

ARM_LOG_RE = re.compile(r"^(\d{8})_(\d{2})_(\d{2})_(\d{2})\sArm\s(Closed|Opened)\.txt$")


def parse_arm_logs():
    """Return list of arm action dicts sorted newest-first.

    Each entry: {"type": "arm", "action", "timestamp", "datetime"}
    """
    base_path = Path(config.EVENTS_DIR)
    if not base_path.exists():
        return []
    actions = []
    for fname in os.listdir(base_path):
        m = ARM_LOG_RE.match(fname)
        if not m:
            continue
        date_str, h, mi, s, action_type = m.groups()
        ts = f"{date_str}_{h}{mi}{s}"
        dt = datetime.strptime(ts, "%Y%m%d_%H%M%S")
        action_label = "Arm Closed" if action_type == "Closed" else "Arm Opened"
        actions.append({
            "type": "arm",
            "action": action_label,
            "timestamp": ts,
            "datetime": dt,
        })
    actions.sort(key=lambda a: a["datetime"], reverse=True)
    return actions

# (group_events and _make_cluster moved to MonitorApp.grouping — compactor
# Plan 01-01, D-01; re-exported at the top of this module.)

app = Flask(__name__, template_folder="templates")


@app.context_processor
def inject_version():
    """Make APP_VERSION available in all templates."""
    return {"APP_VERSION": config.VERSION}


def get_feeder_state():
    """Read the current feeder arm state from state.txt.

    Returns a dict with arm_state and timestamp keys.
    Never raises - always returns HTTP 200-compatible data.
    """
    if not config.STATE_FILE.exists():
        logger.warning("state.txt not found at %s", config.STATE_FILE)
        return {"arm_state": "unknown", "timestamp": None}

    content = _read_state_with_retry(config.STATE_FILE)
    if not content:
        logger.warning("state.txt returned empty after retry")
        return {"arm_state": "unknown", "timestamp": None}

    return {
        "arm_state": content.strip().lower(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.route("/api/state")
def api_state():
    """Return current feeder arm state as JSON."""
    return jsonify(get_feeder_state()), 200


@app.route("/snapshot")
def snapshot():
    """Serve the latest camera snapshot image."""
    image_bytes = _read_image_with_retry(
        config.SNAPSHOT_FILE, SNAPSHOT_RETRY_COUNT, SNAPSHOT_RETRY_DELAY_MS
    )
    if image_bytes is not None:
        resp = Response(image_bytes, mimetype="image/jpeg")
        resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        resp.headers["Pragma"] = "no-cache"
        return resp
    logger.warning("Snapshot unavailable after retries")
    return "Image unavailable (file locked)", 503


@app.route("/")
def dashboard():
    """Serve the feeder dashboard page."""
    return render_template("dashboard.html"), 200


@app.route("/events")
def events_page():
    """Serve the event history page."""
    return render_template("timeline.html"), 200


@app.route("/api/event/images/<path:date_str>")
def api_event_images(date_str):
    """Return list of image names for a cluster date."""
    base_path = Path(config.EVENTS_DIR)
    if not base_path.exists():
        return jsonify({"date": date_str, "images": []}), 200

    prefix = f"{date_str}_"
    images = []
    for fname in os.listdir(base_path):
        if not fname.startswith(prefix):
            continue
        m = EVENT_FILENAME_RE.match(fname)
        if not m:
            continue  # skip non-event files
        date_str_part, h, mi, s, animal = m.groups()
        images.append({
            "name": fname,
            "timestamp": f"{date_str_part}_{h}{mi}{s}",
        })

    images.sort(key=lambda i: i["timestamp"])
    return jsonify({"date": date_str, "images": images}), 200


@app.route("/api/event/image/<path:filename>")
def api_event_image(filename):
    """Serve raw JPEG bytes via send_file() with safe_join validation."""
    # Validate filename against EVENT_FILENAME_RE first (whitelist)
    if not EVENT_FILENAME_RE.match(filename):
        abort(404)

    filepath = safe_join(str(Path(config.EVENTS_DIR)), filename)
    if not filepath or not os.path.isfile(filepath):
        abort(404)

    # Retry on file-lock from AnimalDetector writes
    for attempt in range(1, SNAPSHOT_RETRY_COUNT + 1):
        try:
            image_bytes = Path(filepath).read_bytes()
            break
        except (PermissionError, OSError) as exc:
            remaining = SNAPSHOT_RETRY_COUNT - attempt
            logger.warning(
                "Event image read attempt %d/%d failed (%s); %s retry(s) left",
                attempt, SNAPSHOT_RETRY_COUNT, exc, remaining,
            )
            if remaining > 0:
                time.sleep(SNAPSHOT_RETRY_DELAY_MS / 1000.0)
    else:
        logger.error("Event image read failed after %d attempts: %s", SNAPSHOT_RETRY_COUNT, filepath)
        abort(503)

    return send_file(filepath, mimetype="image/jpeg", max_age=86400)


# --- Static asset: opossum icon ---

OPOSSUM_ICON_PATH = Path(__file__).parent.parent / "opossum32x32.jpg"
OPOSSUM_PHOTO_PATH = Path(__file__).parent.parent / "opossum.jpg"


@app.route("/opossum-icon.jpg")
def opossum_icon():
    """Serve the 32×32 opossum icon used in event timelines."""
    if not OPOSSUM_ICON_PATH.exists():
        abort(404)
    return send_file(str(OPOSSUM_ICON_PATH), mimetype="image/jpeg", max_age=86400)


@app.route("/opossum-photo.jpg")
def opossum_photo():
    """Serve the full-res opossum photo (used for event detail backdrop)."""
    if not (OPOSSUM_PHOTO_PATH := Path(__file__).parent.parent / "opossum.jpg").exists():
        abort(404)
    return send_file(str(OPOSSUM_PHOTO_PATH), mimetype="image/jpeg", max_age=86400)


# --- Static asset: per-cat icons ---
# Unlike opossum32x32.jpg (which sits at the MonitorAppweb ROOT and is reached via
# parent.parent), the cat icons live INSIDE the package (MonitorApp/icons/) so the
# compactor's deploy bundle (robocopy .../MonitorApp /E) carries them automatically.

ICONS_DIR = Path(__file__).parent / "icons"


def _load_icon_map():
    """Load the name->icon mapping from icon_map.json. IMPORT-SAFE.

    Returns a dict, or {} on any failure. The try/except is load-bearing:
    compactor/tests/test_seam.py and test_parity.py do
    `from MonitorApp.app import ...`, so a missing or corrupt config must never
    raise at import time and break the compactor's seam or web startup.
    """
    path = Path(__file__).parent / "icon_map.json"
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            return data
        logger.warning("icon_map.json is not a JSON object; using empty map")
        return {}
    except (OSError, ValueError) as exc:
        logger.warning("icon_map.json load failed (%s); using empty map", exc)
        return {}


ICON_MAP = _load_icon_map()


@app.route("/icons/<path:filename>")
def serve_icon(filename):
    """Serve a per-cat SVG icon from MonitorApp/icons/.

    Guarded like api_event_image: a .svg extension whitelist plus safe_join keep
    the route from reading arbitrary files or traversing out of the icons dir.
    """
    if not filename.endswith(".svg"):
        abort(404)
    filepath = safe_join(str(ICONS_DIR), filename)
    if not filepath or not os.path.isfile(filepath):
        abort(404)
    return send_file(filepath, mimetype="image/svg+xml", max_age=86400)


@app.route("/api/events")
def api_events():
    """Return JSON array of time-clustered event groups + arm action markers."""
    if not Path(config.EVENTS_DIR).exists():
        return jsonify([]), 200

    entries = enumerate_events()
    clusters = group_events(entries)

    # Parse arm actions and merge into the same list
    arm_actions = parse_arm_logs()

    # Convert cluster dicts to match timeline template expectations
    cluster_entries = []
    for c in clusters:
        # Additive per-cat icon (WEB-01): resolve the label to an icon filename,
        # then expose it as a URL or null. ICON_MAP is read from the module global
        # on each iteration (not snapshotted) so tests can monkeypatch it.
        icon_fn = resolve_icon(c["animal"], ICON_MAP)
        cluster_entries.append({
            "id": c["id"],
            "start_ts": c["start_ts"],
            "end_ts": c["end_ts"],
            "animal": c["animal"],
            "species": extract_species(c["animal"]),
            "icon": ("/icons/" + icon_fn) if icon_fn else None,
            "event_count": c["event_count"],
            "last_modified": c["last_modified"],
            "_dt": datetime.fromisoformat(c["last_modified"]),
        })

    # Merge clusters + arm actions, sort by datetime descending
    all_entries = cluster_entries + arm_actions
    all_entries.sort(key=lambda e: e.get("_dt", e.get("datetime")), reverse=True)

    # Limit to newest 50 entries
    all_entries = all_entries[:50]

    # Strip internal _dt key before returning JSON
    result = []
    for e in all_entries:
        out = {k: v for k, v in e.items() if not k.startswith("_")}
        result.append(out)

    return jsonify(result), 200


if __name__ == "__main__":
    app.run(host=config.HOST, port=config.PORT, debug=False)
