"""Cat identification via the local Ollama vision model (IDENT-01/03/05, D-06).

The module's public surface (pinned by tests/test_identify.py):

  - select_probes(n, probe_count, margin)  — PURE probe selection (D-12/D-13).
  - majority_vote(raw_names)                — PURE vote (IDENT-03, pitfall 9).
  - classify_retryable(exc)                 — the D-06 retry surface.
  - identify_event(images_b64, cfg, prompt_text, chat=None) — the I/O wrapper.
  - load_prompt_text(cfg)                   — prompt-file resolution (D-08).

Design invariants:
  - ONE client.chat() call per probe image (three separate calls for three
    probes — a single call with three images yields ONE response and no
    majority is possible; IDENT-03).
  - The `chat` parameter is the injection seam: when None the function builds
    a real ollama.Client from the config LAZILY, so importing this module
    never requires the `ollama` package to be present.
  - D-06: only connection and timeout errors are retried. A ResponseError
    (httpx.HTTPStatusError wrapper, e.g. 404 model-not-found) or a pydantic
    ValidationError (array content — pitfall 4) is a probe failure and is
    NEVER retried. Probe failures are logged per probe so the pattern is
    visible in the run report (assumption A-ARRAY-CONTENT mitigation).
  - D-11: (UnNamed) marks a cat that failed identification; (No Name) marks
    a species that is never named. The two strings never collapse into one.
  - The test prompt's `NoName` sentinel maps to UNNAMED via NO_NAME_SENTINELS
    (pitfall 8): for a cat-labeled event, "the LLM says no cat" is an
    identification failure.

This module holds NO gap constant (GROUP-02) — it does no event math.
"""

import base64
import logging
import time
from pathlib import Path
from typing import Callable, List, Optional

from compactor.config import CompactorConfig, ConfigError, resolve_prompt_file
from compactor.naming import sanitize_name

logger = logging.getLogger(__name__)

# D-11: (UnNamed) = a cat that failed identification. Distinct from the
# pipeline's (No Name) = a species never named. The two never collapse.
UNNAMED = "UnNamed"

# Pitfall 8: the initial test prompt returns the literal string NoName when it
# sees no cat. For a cat-labeled event that is an identification failure under
# D-11, so it maps to UNNAMED. Casefolded comparison set — a single module
# constant, revisitable if the real roster prompt ever wants NoName as a name.
NO_NAME_SENTINELS = frozenset({"noname"})

# D-06 retry surface: import httpx and the pydantic error type DEFENSIVELY so
# this module still imports if the package layout changes.
try:  # pragma: no cover - defensive import
    import httpx as _httpx

    _HTTPX_TIMEOUT_EXCEPTION = _httpx.TimeoutException
except ImportError:  # pragma: no cover - defensive import
    _httpx = None
    _HTTPX_TIMEOUT_EXCEPTION = None

try:  # pragma: no cover - defensive import
    from pydantic import ValidationError as _PydanticValidationError
except ImportError:  # pragma: no cover - defensive import
    _PydanticValidationError = None


def select_probes(n: int, probe_count: int, margin: int) -> List[int]:
    """Evenly spaced probe indices, excluding outlier ends when possible.

    PURE and deterministic (D-12/D-13):
      - n <= probe_count -> every index (D-13 graceful degradation).
      - n - 2*margin >= probe_count -> evenly spaced over the interior span
        [margin, n - margin) (D-12: exclude the outlier ends — the cat is
        smallest and hardest to see as it approaches and leaves).
      - otherwise -> evenly spaced over [0, n) (the margin is "if possible").
    """
    if n <= probe_count:
        return list(range(n))
    lo, hi = (margin, n - margin) if n - 2 * margin >= probe_count else (0, n)
    span = hi - lo
    if probe_count > 1:
        return [lo + round(k * (span - 1) / (probe_count - 1)) for k in range(probe_count)]
    return [lo]


def majority_vote(raw_names: List[str]) -> str:
    """The IDENT-03 vote over the probe responses, in chronological order.

    PURE. Comparison is casefold + whitespace-collapse + trim (sanitize_name
    already collapses/trims; casefold makes the comparison case-insensitive).
    A vote is valid only if non-empty after sanitization (IDENT-05). The
    test prompt's NoName sentinel maps to UNNAMED (pitfall 8).

    Threshold: (len(raw_names) // 2) + 1 over the number of probes actually
    sent — 2-of-3 for three probes, unanimity for one or two (D-13). The
    winner is recorded in the casing of the FIRST chronological response that
    matches the winner (D-10). No threshold met -> UNNAMED.
    """
    if not raw_names:
        return UNNAMED
    threshold = (len(raw_names) // 2) + 1
    counts: dict = {}
    first_casing: dict = {}
    for raw in raw_names:
        sanitized = sanitize_name(raw) if raw is not None else ""
        if not sanitized:
            continue  # an empty-after-sanitize vote is invalid (IDENT-05)
        key = sanitized.casefold()
        if key in NO_NAME_SENTINELS:
            key = UNNAMED.casefold()
            sanitized = UNNAMED
        counts[key] = counts.get(key, 0) + 1
        if key not in first_casing:
            first_casing[key] = sanitized  # D-10: first chronological casing
    for key, count in counts.items():
        if count >= threshold:
            return first_casing[key]
    return UNNAMED


def classify_retryable(exc: BaseException) -> bool:
    """The D-06 retry surface: connection and timeout errors ONLY.

    True for the Python builtin ConnectionError (which the ollama package
    raises when it wraps httpx.ConnectError) and httpx.TimeoutException (and
    subclasses). False for everything else — including the package's
    ResponseError (httpx.HTTPStatusError wrapper, e.g. 404 model-not-found)
    and any pydantic ValidationError (array content — pitfall 4).
    """
    if isinstance(exc, ConnectionError):
        return True
    if _HTTPX_TIMEOUT_EXCEPTION is not None and isinstance(exc, _HTTPX_TIMEOUT_EXCEPTION):
        return True
    if _PydanticValidationError is not None and isinstance(exc, _PydanticValidationError):
        return False  # D-06: never retried — explicit for the record
    return False


def _extract_content_text(response) -> str:
    """Extract the response text handling BOTH content shapes (D-07).

    message.content may be a string OR an array of {text} parts (vision
    models can return array content). With the ollama package, array content
    raises a pydantic ValidationError inside client.chat() BEFORE compactor
    code can inspect it (pitfall 4) — the caller treats that as a probe
    failure. This extractor still handles the array shape defensively for the
    injection seam and future package changes.
    """
    if isinstance(response, dict):
        message = response.get("message")
        content = message.get("content") if isinstance(message, dict) else None
    else:
        message = getattr(response, "message", None)
        content = getattr(message, "content", None)
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict):
                parts.append(str(part.get("text", "")))
            else:
                parts.append(str(getattr(part, "text", "")))
        return " ".join(p for p in parts if p)
    return str(content)


def _build_chat(cfg: CompactorConfig) -> Callable:
    """Construct the real chat callable LAZILY (import-time independence).

    Importing compactor.identify never requires the `ollama` package; this
    function is the only place it is imported.
    """
    import ollama

    client = ollama.Client(
        host=cfg.ollama_endpoint, timeout=cfg.ollama_timeout_seconds
    )

    def chat(**kwargs):
        return client.chat(**kwargs)

    return chat


def _probe_call_kwargs(cfg: CompactorConfig, b64: str, prompt_text: str) -> dict:
    """The verified call shape (02-RESEARCH Pattern 3).

    options is present only when cfg.ollama_num_ctx is not None. Images are
    passed as base64 strings, which the package forwards verbatim.
    """
    kwargs = {
        "model": cfg.ollama_model,
        "messages": [{"role": "user", "content": prompt_text, "images": [b64]}],
        "stream": False,
        "think": True,
        "keep_alive": cfg.ollama_keep_alive,
    }
    if cfg.ollama_num_ctx is not None:
        kwargs["options"] = {"num_ctx": cfg.ollama_num_ctx}
    return kwargs


def _probe_with_retry(chat: Callable, b64: str, cfg: CompactorConfig, prompt_text: str) -> Optional[str]:
    """ONE probe: up to cfg.identify_retries attempts, retrying ONLY D-06 errors.

    Returns the extracted response text, or None when the probe failed (every
    attempt raised). A non-retryable failure is a probe failure and is never
    retried (D-06). Probe failures are logged per probe so the pattern is
    visible in the run report.
    """
    attempts = max(1, cfg.identify_retries)
    last_exc: Optional[BaseException] = None
    for attempt in range(1, attempts + 1):
        try:
            response = chat(**_probe_call_kwargs(cfg, b64, prompt_text))
            return _extract_content_text(response)
        except Exception as exc:  # noqa: BLE001 — classified below (D-06)
            last_exc = exc
            if not classify_retryable(exc):
                logger.warning(
                    "probe failure (not retryable, D-06): %s: %s",
                    type(exc).__name__,
                    exc,
                )
                return None
            logger.warning(
                "probe attempt %d/%d failed with retryable error: %s: %s",
                attempt,
                attempts,
                type(exc).__name__,
                exc,
            )
    logger.warning(
        "probe exhausted %d attempt(s) on retryable errors; last: %s: %s",
        attempts,
        type(last_exc).__name__ if last_exc else "?",
        last_exc,
    )
    return None


def identify_event(
    images_b64: List[str],
    cfg: CompactorConfig,
    prompt_text: str,
    chat: Optional[Callable] = None,
) -> str:
    """Identify the cat in one event: probe selection -> N chat calls -> vote.

    The I/O wrapper. Selects the probes (D-12/D-13), makes ONE chat() call
    per probe image (three separate calls for three probes — a single call
    with three images yields ONE response and no majority is possible),
    classifies each exception (D-06), retries only the retryable ones up to
    cfg.identify_retries attempts, and feeds the surviving responses to
    majority_vote.

    `chat` is the injection seam: when None the function builds a real client
    from the config LAZILY; tests pass a fake callable.

    Returns the voted name (sanitized by naming.sanitize_name inside
    majority_vote) or UNNAMED when no threshold is met (D-02 fallback: the
    event is still culled and renamed — the run does not abort).
    """
    if not images_b64:
        return UNNAMED
    probe_idx = select_probes(len(images_b64), cfg.probe_count, cfg.probe_margin)
    if chat is None:
        chat = _build_chat(cfg)
    responses: List[str] = []
    total = len(probe_idx)
    # Progress lines (INFO): a vision + thinking probe can take tens of
    # seconds, and _probe_with_retry only logs on FAILURE — without these a
    # slow-but-working pass looks frozen on stderr.
    for n, idx in enumerate(probe_idx, 1):
        logger.info(
            "probe %d/%d: sending image to %s (model %s)...",
            n, total, cfg.ollama_endpoint, cfg.ollama_model,
        )
        start = time.monotonic()
        text = _probe_with_retry(chat, images_b64[idx], cfg, prompt_text)
        elapsed = time.monotonic() - start
        if text is not None:
            logger.info("probe %d/%d: responded in %.1fs", n, total, elapsed)
            responses.append(text)
        else:
            logger.warning(
                "probe %d/%d: no usable response after %.1fs", n, total, elapsed
            )
    return majority_vote(responses)


def load_prompt_text(cfg: CompactorConfig) -> str:
    """Read the identification prompt from the file named by cfg.prompt_file.

    A relative prompt_file resolves against the PARENT DIRECTORY OF THE CONFIG
    FILE (not the cwd), so the CLI works from any directory. A missing or
    empty prompt file raises ConfigError naming the path — a missing prompt
    must not silently become an empty prompt.
    """
    path: Path = resolve_prompt_file(cfg)
    if not path.is_file():
        raise ConfigError(f"prompt file not found: {path}")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"prompt file could not be read: {path}: {exc}")
    if not text.strip():
        raise ConfigError(f"prompt file is empty: {path}")
    return text
