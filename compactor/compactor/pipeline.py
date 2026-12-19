"""The atomic per-event pass orchestrator (Phase 02, Plans 02-01/02-02).

This module is the phase's architectural core. For each SETTLED + UNCOMPACTED
event it performs, in this exact order and no other (D-01):

  1. RESOLVE NAME — zero filesystem mutation. Non-cat species get the fixed
     marker string "No Name" and make no LLM call; cat labels go through
     identify.identify_event (Plan 02-02: probe selection -> N Ollama calls ->
     majority vote -> sanitize_name). A failed identification is visibly
     "UnNamed" (D-11), never a fabricated name.
  2. COMPUTE THE KEEP-SET purely — select_kept -> apply_gap_cap -> guarded_kept.
  3. RENAME ALL KEPT files to the marked format (Path.replace, chronological).
  4. DELETE CULLED files (Path.unlink).

Rename-before-delete is the load-bearing invariant: marking is committed before
any deletion, so a mid-pass stop leaves marked files plus an unmarked remainder
(never a culled-but-unmarked file), and the next run converges (IDEM-03).

The event gap (CULL-02) is the IMPORTED EVENT_GAP_SECONDS from the seam — never
a literal here (GROUP-02). This module does NOT import MonitorApp directly; it
goes through compactor.grouping / compactor.cull (test_seam.py enforces the
single import site).
"""

import base64
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from compactor import audit
from compactor.config import (
    CompactorConfig,
    effective_settling_threshold,
    resolve_audit_log,
)
from compactor.cull import apply_gap_cap, guarded_kept, select_kept
from compactor.grouping import EVENT_GAP_SECONDS
from compactor.identify import identify_event, load_prompt_text
from compactor.naming import sanitize_name
from compactor.report import EventRow, RunReport, format_cull_curve_summary

logger = logging.getLogger(__name__)

# Bounded-retry constants for filesystem mutation (C9 / D-03). Placed at module
# top mirroring MonitorAppweb app.py's convention (MIN_JPEG_SIZE etc.).
RETRY_ATTEMPTS = 3
RETRY_DELAY_S = 0.25

# D-11: (No Name) = a species never named (opossum / "bad animals"); it stays
# DISTINCT from (UnNamed) = a cat that failed identification (Plan 02-02).
NO_NAME = "No Name"


def is_uncompacted(ev) -> bool:
    """IDEM-01: True when the event's normalized label contains NO ASCII open
    parenthesis — i.e. the event has NOT been compacted and must be processed.

    A label containing '(' is a compactor-written marker (sanitized names never
    contain parentheses, so a '(' is unambiguous) -> already compacted -> skip.
    An empty label has no parenthesis -> uncompacted -> processed.
    """
    return "(" not in ev.animal


def is_cat(ev) -> bool:
    """IDENT-02: cat eligibility is a case-insensitive EXACT match on the
    already-normalized label (pitfall 6) — NOT a prefix or substring test.
    """
    return ev.animal.lower() == "cat"


def marked_name(original_stem: str, species: str, name: str) -> str:
    """IDENT-04 / C4: compose the marked filename.

    <datetime-prefix> <species> (<name>).jpg, where <datetime-prefix> is the
    original stem's YYYYMMDD_HH_MM_SS (the substring before the first space),
    preserved byte-for-byte. Any other prefix format silently breaks
    EVENT_FILENAME_RE and the image vanishes from the web app.
    """
    prefix = original_stem.split(" ", 1)[0]  # YYYYMMDD_HH_MM_SS
    return f"{prefix} {species} ({name}).jpg"


def _audit_entry(ev, action: str, src, dst, name: str) -> dict:
    """One audit record (T-02-09): a flat dict, one JSON line per record.

    Built AFTER the filesystem operation succeeds — a failed operation produces
    no record. `dst` is None for a delete; `name` is the resolved name
    component composed into the target filename ("" when none applies).
    """
    return {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event_date": ev.date_str,
        "event_label": ev.animal,
        "action": action,
        "src": str(src),
        "dst": str(dst) if dst is not None else None,
        "name": name,
        "outcome": "ok",
    }


def with_retry(fn, attempts: int = RETRY_ATTEMPTS, delay_s: float = RETRY_DELAY_S):
    """Bounded retry on file locks (C9 / D-03), mirroring app.py's
    _read_image_with_retry: catch (PermissionError, OSError), log the attempt
    counter, sleep between attempts, and re-raise after exhaustion so the
    per-event isolation records it.
    """
    last = None
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except (PermissionError, OSError) as exc:
            last = exc
            remaining = attempts - attempt
            logger.warning(
                "filesystem mutation attempt %d/%d failed (%s); %d retry(s) left",
                attempt, attempts, exc, remaining,
            )
            if remaining > 0:
                time.sleep(delay_s * attempt)  # simple linear backoff
    raise last


def _encode_event_images(ev, cfg: CompactorConfig) -> List[str]:
    """Base64-encode the event's member images, in chronological order.

    The images leave the host ONLY for the configured Ollama endpoint (the
    plan's privacy prohibition: no silent cloud fallback, no telemetry, no
    second HTTP stack). File reads use the bounded retry (C9 / D-03) — the
    detector may still be writing a file the settling filter let through.
    """
    events_dir = Path(cfg.events_dir)
    encoded: List[str] = []
    for member in ev.members:
        src = events_dir / member["name"]
        data = with_retry(lambda s=src: s.read_bytes())
        encoded.append(base64.b64encode(data).decode("ascii"))
    return encoded


def _resolve_name(ev, cfg: CompactorConfig) -> str:
    """Step 1 of the pass: resolve the event's name with ZERO filesystem mutation.

    Non-cat labels get the fixed marker string "No Name" (D-11) and make no LLM
    call. Cat labels go through identify.identify_event (Plan 02-02): probe
    selection -> N Ollama calls -> majority vote. The name that comes back is
    sanitized by naming.sanitize_name before it is composed into the marked
    filename (IDENT-05 / T-02-04). A failed identification is visibly
    "UnNamed" (D-02/D-11), never a fabricated name.
    """
    if is_cat(ev):
        prompt_text = load_prompt_text(cfg)
        images_b64 = _encode_event_images(ev, cfg)
        raw_name = identify_event(images_b64, cfg, prompt_text)
        return sanitize_name(raw_name)
    return NO_NAME


def _skipped_row(ev) -> EventRow:
    """A row for an event the pass did NOT mutate (in-progress or already compacted)."""
    return EventRow(
        date_str=ev.date_str,
        animal=ev.animal,
        images=ev.event_count,
        would_cull=0,
        kept=0,
        status="skipped-in-progress",
    )


def _apply_one_event(ev, cfg: CompactorConfig) -> EventRow:
    """Process ONE event through the atomic pass. Raises on failure — the caller
    (apply_events) isolates per-event (SAFE-02).
    """
    # Settling filter (SAFE-04): in-progress events are skipped.
    if ev.in_progress:
        return _skipped_row(ev)
    # Idempotency (IDEM-01): already-compacted (marked) events are skipped.
    if not is_uncompacted(ev):
        return _skipped_row(ev)

    # Step 1: RESOLVE NAME (zero filesystem mutation — D-01).
    name = _resolve_name(ev, cfg)

    # Step 2: COMPUTE THE KEEP-SET purely (curve -> gap cap -> guards). The gap
    # is the IMPORTED EVENT_GAP_SECONDS — never a literal (GROUP-02).
    timestamps = [m["datetime"] for m in ev.members]
    kept_idx = select_kept(timestamps, cfg.cull_curve)
    kept_idx = apply_gap_cap(timestamps, kept_idx, EVENT_GAP_SECONDS)
    kept_idx = guarded_kept(timestamps, kept_idx)

    # Step 3: RENAME ALL KEPT files to the marked format. kept_idx is ascending
    # => chronological rename order. Path.replace (never Path.rename, which
    # raises FileExistsError onto an existing target).
    events_dir = Path(cfg.events_dir)
    kept_set = set(kept_idx)
    renamed = 0
    for idx in kept_idx:
        member = ev.members[idx]
        src = events_dir / member["name"]
        stem = Path(member["name"]).stem
        target = events_dir / marked_name(stem, ev.animal, name)
        with_retry(lambda s=src, t=target: s.replace(t))
        # T-02-09: the record is appended AFTER the operation succeeds — a
        # failed rename produces no record (with_retry re-raises on exhaustion).
        audit.record(_audit_entry(ev, "rename", src, target, name))
        renamed += 1

    # Step 4: DELETE CULLED files (Path.unlink). Rename-before-delete: the kept
    # files are already marked, so deletion never outruns marking.
    culled = 0
    for idx in range(len(ev.members)):
        if idx in kept_set:
            continue
        member = ev.members[idx]
        src = events_dir / member["name"]
        with_retry(lambda s=src: s.unlink())
        # T-02-09: appended AFTER the delete succeeds; dst is null for a delete.
        audit.record(_audit_entry(ev, "delete", src, None, name))
        culled += 1

    return EventRow(
        date_str=ev.date_str,
        animal=ev.animal,
        images=ev.event_count,
        would_cull=len(ev.members) - len(kept_idx),
        kept=len(kept_idx),
        status="processed",
        renamed=renamed,
        culled=culled,
        name=name,
    )


def apply_events(events, cfg: CompactorConfig, run_time) -> RunReport:
    """The atomic per-event pass (D-01). Returns a RunReport (dry_run=False).

    Iterates events in the scanner's stable order, wrapping each in its own
    try/except so one bad event lands in the report's Errors section and the run
    continues (SAFE-02). Only settled + uncompacted events are mutated.

    The audit log (T-02-09) is configured ONCE per run from the config: every
    successful rename and delete appends one JSONL record through audit.record.
    """
    audit.configure(resolve_audit_log(cfg))
    rows: List[EventRow] = []
    errors: List[str] = []
    total = len(events)
    # Progress line (INFO) per event: an --apply pass over a large events dir
    # is many minutes of quiet work otherwise (each cat event alone can take
    # ~90s of Ollama probes). The index lets the operator gauge progress.
    for n, ev in enumerate(events, 1):
        logger.info(
            "event %d/%d: %s %s (%d images)",
            n, total, ev.date_str, ev.animal, ev.event_count,
        )
        try:
            rows.append(_apply_one_event(ev, cfg))
        except Exception as exc:  # isolation boundary — record and continue
            errors.append(f"{ev.date_str} {ev.animal}: {exc}")
            rows.append(
                EventRow(
                    date_str=ev.date_str,
                    animal=ev.animal,
                    images=ev.event_count,
                    would_cull=0,
                    kept=0,
                    status="error",
                )
            )
    return RunReport(
        run_time=run_time.isoformat(),
        events_dir=cfg.events_dir,
        dry_run=False,
        settling_threshold=effective_settling_threshold(cfg),
        cull_curve_summary=format_cull_curve_summary(cfg.cull_curve),
        events=rows,
        errors=errors,
    )
