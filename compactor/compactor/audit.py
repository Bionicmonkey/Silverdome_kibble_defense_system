"""The audit log for destructive operations (T-02-09, Plan 02-03).

Every successful rename and every successful delete appends exactly one JSONL
record. The log is APPEND-ONLY: the compactor never truncates, rewrites, or
rotates it — the record of destructive operations must outlive the run that
produced it and must never be silently rewritten.

Audit writes are best-effort and NON-BLOCKING: a failed write logs a warning
and the filesystem operation still proceeds. The compactor never aborts a run
because the audit log is unwritable — the destructive operation is the point;
the audit is the record.

Record shape (a flat dict, one JSON line per record):

  ts          ISO 8601 UTC timestamp of the operation
  event_date  the event's YYYYMMDD
  event_label the normalized species label
  action      "rename" | "delete"
  src         the absolute source path
  dst         the absolute target path (null for a delete)
  name        the resolved name component ("" when none applies)
  outcome     "ok" | "error"

The public surface is `record(entry)` — the single append point. `configure`
is the wiring seam the pipeline uses once per run to point the module at the
configured audit log path (resolved from the config file, mirroring
resolve_prompt_file).
"""

import json
import logging
from pathlib import Path
from typing import Optional, Union

logger = logging.getLogger(__name__)

# The module-level audit log path, configured once per run by the pipeline
# wiring (audit.configure). None => record() is a no-op (audit disabled).
_log_path: Optional[Path] = None


def configure(log_path: Optional[Union[str, Path]]) -> None:
    """Set the module-level audit log path. None disables audit writes.

    Called once per run by pipeline.apply_events with the path resolved from
    the config (config.resolve_audit_log). The path is a runtime artifact
    location, never part of the events dir (the plan's safety prohibition).
    """
    global _log_path
    _log_path = Path(log_path) if log_path is not None else None


def record(entry: dict) -> None:
    """Append one JSON line to the configured audit log.

    Best-effort and non-blocking: any OSError is logged as a warning and
    swallowed — the compactor never aborts a run because the audit log is
    unwritable. The file is opened in append mode ("a", utf-8), one
    json.dumps line plus a newline per record: the compactor never truncates,
    rewrites, or rotates the log.
    """
    if _log_path is None:
        return
    try:
        with open(_log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as exc:
        logger.warning(
            "audit write failed (%s: %s) — continuing; the destructive "
            "operation is the point, the audit is the record",
            type(exc).__name__,
            exc,
        )
