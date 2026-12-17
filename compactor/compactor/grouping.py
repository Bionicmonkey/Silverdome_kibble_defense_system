"""THE adapter seam (GROUP-01) — the ONLY compactor module that imports MonitorApp.

The compactor must think about event ranges EXACTLY the way MonitorAppweb does
(same grouping algorithm, same gap, same label normalization). This module is
the single bridge: it re-exports MonitorAppweb's grouping symbols verbatim and
provides set_events_dir() to point MonitorAppweb's enumerator at the compactor's
configured events directory (CONF-01).

No other compactor module may import MonitorApp — enforced by
tests/test_seam.py::test_seam_is_only_monitorapp_import.
"""

from pathlib import Path

from MonitorApp import config as _monitor_config
from MonitorApp.grouping import (  # noqa: F401  (re-export: the seam IS the API)
    EVENT_GAP_SECONDS,
    EVENT_FILENAME_RE,
    ANIMAL_LABEL_VARIANT_SUFFIXES,
    normalize_animal_label,
    enumerate_events,
    group_events,
)


def set_events_dir(path) -> None:
    """Point MonitorAppweb's enumerator at the compactor's configured dir (CONF-01).

    MonitorApp.grouping.enumerate_events() reads config.EVENTS_DIR at CALL time,
    so this assignment takes effect on the next enumerate_events() call.
    """
    _monitor_config.EVENTS_DIR = Path(path)