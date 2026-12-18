"""Identification contract tests (Phase 02, Plan 02-02).

The first mocked-HTTP tests in the repo: a fake `chat` callable is injected
into identify_event rather than monkeypatching a module global (the injection
seam is the contract). Pinned contracts:

  - probe selection (D-12/D-13): fewer images than probe_count -> every index;
    large event -> outlier ends excluded, probes evenly spaced over the
    interior; deterministic.
  - majority vote (IDENT-03, pitfall 9): 2-of-3 for three probes; unanimity
    for one or two; case-insensitive comparison with the FIRST chronological
    casing recorded (D-10); empty-after-sanitize votes are invalid; the test
    prompt's NoName sentinel maps to UnNamed (pitfall 8).
  - retry classification (D-06): ConnectionError and httpx.TimeoutException
    are retryable; ResponseError and pydantic ValidationError are NOT. The
    retry count observed by the fake callable matches cfg.identify_retries
    for a retryable failure and is 1 for a non-retryable one.
  - gap purity: no literal gap value appears in identify.py or naming.py
    (same source-scan technique as test_seam.py::TestGapConstantPurity).
"""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))

from compactor.config import CullTier, CompactorConfig
from compactor.identify import (
    UNNAMED,
    classify_retryable,
    identify_event,
    majority_vote,
    select_probes,
)


def make_config(**overrides):
    """A CompactorConfig for the identify tests (endpoint never contacted —
    the chat callable is injected)."""
    kwargs = dict(
        events_dir=str(PROJECT_ROOT),
        settling_threshold_seconds=None,
        cull_curve=[CullTier(60, 1), CullTier(None, 10)],
        probe_count=3,
        ollama_endpoint="http://127.0.0.1:11434",
        ollama_model="qwencritter25",
        ollama_timeout_seconds=120,
        ollama_keep_alive="5m",
        ollama_num_ctx=None,
        prompt_file="identify_prompt.txt",
        probe_margin=3,
        identify_retries=3,
    )
    kwargs.update(overrides)
    return CompactorConfig(**kwargs)


class TestSelectProbes:
    """D-12/D-13: probe selection is deterministic and degrades gracefully."""

    def test_fewer_images_than_probe_count_returns_all(self):
        """D-13: an event smaller than probe_count sends every image."""
        assert select_probes(2, 3, 3) == [0, 1]
        assert select_probes(1, 3, 3) == [0]
        assert select_probes(3, 3, 3) == [0, 1, 2]

    def test_empty_event_returns_nothing(self):
        assert select_probes(0, 3, 3) == []

    def test_large_event_excludes_outlier_ends(self):
        """D-12: the first and last `margin` indices are excluded when the
        event is large enough; probes are evenly spaced over the interior."""
        probes = select_probes(46, 3, 3)  # median real event size
        assert len(probes) == 3
        assert probes == sorted(probes), "probes must be ascending"
        assert probes[0] >= 3, "first margin indices excluded"
        assert probes[-1] <= 46 - 1 - 3, "last margin indices excluded"
        # Even spacing over the interior span [3, 43): 3 probes, span 40.
        assert probes == [3, 22, 42] or probes == [3, 23, 42] or probes == [3, 22, 41]

    def test_margin_is_if_possible(self):
        """When the event is too small to exclude the ends, use what's
        available (D-12 'if possible')."""
        probes = select_probes(8, 3, 3)  # 8 - 6 = 2 < 3 -> full span
        assert len(probes) == 3
        assert probes[0] >= 0
        assert probes[-1] <= 7

    def test_deterministic(self):
        """Same input -> same output (the formula is deterministic)."""
        first = select_probes(46, 3, 3)
        for _ in range(5):
            assert select_probes(46, 3, 3) == first

    def test_single_probe_count(self):
        assert select_probes(10, 1, 3) == [3]


class TestMajorityVote:
    """IDENT-03 / pitfall 9: the vote contract."""

    def test_three_agreeing_responses_yield_that_name(self):
        assert majority_vote(["PUMPKIN", "PUMPKIN", "PUMPKIN"]) == "PUMPKIN"

    def test_two_of_three_yield_that_name(self):
        assert majority_vote(["PUMPKIN", "PUMPKIN", "FLUFFY"]) == "PUMPKIN"
        assert majority_vote(["FLUFFY", "PUMPKIN", "PUMPKIN"]) == "PUMPKIN"

    def test_three_disagreeing_yield_unnamed(self):
        """No 2-of-3 agreement -> UnNamed (IDENT-03)."""
        assert majority_vote(["PUMPKIN", "FLUFFY", "MITTENS"]) == UNNAMED

    def test_single_response_requires_unanimity(self):
        """D-13: one probe -> the threshold is unanimity (1 of 1)."""
        assert majority_vote(["PUMPKIN"]) == "PUMPKIN"

    def test_two_responses_require_unanimity(self):
        """D-13: two probes -> 2-of-2 agreement required."""
        assert majority_vote(["PUMPKIN", "PUMPKIN"]) == "PUMPKIN"
        assert majority_vote(["PUMPKIN", "FLUFFY"]) == UNNAMED

    def test_empty_input_is_unnamed(self):
        assert majority_vote([]) == UNNAMED

    def test_case_insensitive_comparison_first_casing_recorded(self):
        """D-10: MrWhiskers and mrwhiskers are the same vote; the RECORDED
        name keeps the FIRST chronological response's casing."""
        assert majority_vote(["MrWhiskers", "mrwhiskers", "MRWHISKERS"]) == "MrWhiskers"
        assert majority_vote(["mrwhiskers", "MrWhiskers", "MRWHISKERS"]) == "mrwhiskers"

    def test_whitespace_collapse_in_comparison(self):
        """Comparison is whitespace-collapsed: 'Mr  Whiskers' == 'Mr Whiskers'.
        The RECORDED name is the sanitized form of the first chronological
        response (whitespace already collapsed by sanitize_name)."""
        assert majority_vote(["Mr  Whiskers", "Mr Whiskers", "Mr Whiskers"]) == "Mr Whiskers"

    def test_empty_after_sanitize_vote_is_invalid(self):
        """IDENT-05: a name that sanitizes to the empty string is an invalid
        vote, not a name."""
        # Two invalid votes + one valid: the valid one cannot reach 2-of-3.
        assert majority_vote(["<<<>>>", "...", "PUMPKIN"]) == UNNAMED
        # Two valid + one invalid: the valid pair wins.
        assert majority_vote(["PUMPKIN", "PUMPKIN", "<<<>>>"]) == "PUMPKIN"

    def test_all_invalid_votes_yield_unnamed(self):
        """If every vote is invalid the event is recorded as (UnNamed)."""
        assert majority_vote(["<<<>>>", "...", "()"]) == UNNAMED

    def test_noname_sentinel_maps_to_unnamed(self):
        """Pitfall 8: the test prompt's NoName sentinel maps to UnNamed."""
        assert majority_vote(["NoName", "NoName", "NoName"]) == UNNAMED
        assert majority_vote(["NoName", "PUMPKIN", "PUMPKIN"]) == "PUMPKIN"
        assert majority_vote(["NoName", "NoName", "PUMPKIN"]) == UNNAMED

    def test_noname_sentinel_case_insensitive(self):
        assert majority_vote(["noname", "NoName", "NONAME"]) == UNNAMED


class TestClassifyRetryable:
    """D-06: only connection and timeout errors are retried."""

    def test_connection_error_is_retryable(self):
        assert classify_retryable(ConnectionError("failed to connect")) is True

    def test_httpx_timeout_is_retryable(self):
        import httpx

        assert classify_retryable(httpx.TimeoutException("timed out")) is True
        assert classify_retryable(httpx.ConnectTimeout("connect timed out")) is True
        assert classify_retryable(httpx.ReadTimeout("read timed out")) is True

    def test_response_error_is_not_retryable(self):
        from ollama import ResponseError

        assert classify_retryable(ResponseError("model not found", 404)) is False

    def test_pydantic_validation_error_is_not_retryable(self):
        from pydantic import ValidationError

        import ollama

        try:
            ollama.ChatResponse.model_validate({"message": 123})
            pytest.fail("expected a ValidationError")
        except ValidationError as exc:
            assert classify_retryable(exc) is False

    def test_other_exceptions_are_not_retryable(self):
        assert classify_retryable(ValueError("garbage")) is False
        assert classify_retryable(OSError("locked")) is False


class TestIdentifyEventRetrySurface:
    """The retry count observed by the fake callable matches the contract."""

    def test_retryable_failure_retries_identify_retries_times(self):
        """A retryable failure is retried up to cfg.identify_retries attempts
        per probe; the event lands as UnNamed (D-02 fallback)."""
        calls = []

        def always_connection_error(**kwargs):
            calls.append(kwargs)
            raise ConnectionError("simulated unreachable Ollama")

        cfg = make_config(identify_retries=3)
        # One image -> one probe -> exactly identify_retries calls.
        result = identify_event(["aGVsbG8="], cfg, "prompt", chat=always_connection_error)
        assert len(calls) == 3, f"expected 3 attempts, observed {len(calls)}"
        assert result == UNNAMED

    def test_non_retryable_failure_is_one_call(self):
        """A ResponseError is a probe failure and is NEVER retried (D-06)."""
        from ollama import ResponseError

        calls = []

        def always_response_error(**kwargs):
            calls.append(kwargs)
            raise ResponseError("model not found", 404)

        cfg = make_config(identify_retries=3)
        result = identify_event(["aGVsbG8="], cfg, "prompt", chat=always_response_error)
        assert len(calls) == 1, f"expected exactly 1 call, observed {len(calls)}"
        assert result == UNNAMED

    def test_one_call_per_probe_image(self):
        """IDENT-03: three probes -> three separate chat calls (a single call
        with three images yields ONE response and no majority is possible)."""
        calls = []

        def fake_chat(**kwargs):
            calls.append(kwargs)

            class _Msg:
                content = "PUMPKIN"

            class _Resp:
                message = _Msg()

            return _Resp()

        cfg = make_config(probe_count=3)
        result = identify_event(["aA==", "bA==", "cA=="], cfg, "prompt", chat=fake_chat)
        assert len(calls) == 3, f"expected 3 calls, observed {len(calls)}"
        assert result == "PUMPKIN"
        # Each call carries exactly ONE image.
        for kwargs in calls:
            assert len(kwargs["messages"][0]["images"]) == 1

    def test_call_shape_matches_verified_payload(self):
        """The call shape is the one verified end-to-end in 02-RESEARCH
        Pattern 3: model, messages, stream, think, keep_alive; options only
        when num_ctx is configured."""
        calls = []

        def fake_chat(**kwargs):
            calls.append(kwargs)

            class _Msg:
                content = "PUMPKIN"

            class _Resp:
                message = _Msg()

            return _Resp()

        cfg = make_config(ollama_num_ctx=None)
        identify_event(["aA=="], cfg, "the prompt", chat=fake_chat)
        assert len(calls) == 1
        kwargs = calls[0]
        assert kwargs["model"] == "qwencritter25"
        assert kwargs["stream"] is False
        assert kwargs["think"] is False
        assert kwargs["keep_alive"] == "5m"
        assert "options" not in kwargs, "options present only when num_ctx is set"
        message = kwargs["messages"][0]
        assert message["role"] == "user"
        assert message["content"] == "the prompt"
        assert message["images"] == ["aA=="]

    def test_options_present_when_num_ctx_configured(self):
        calls = []

        def fake_chat(**kwargs):
            calls.append(kwargs)

            class _Msg:
                content = "PUMPKIN"

            class _Resp:
                message = _Msg()

            return _Resp()

        cfg = make_config(ollama_num_ctx=8192)
        identify_event(["aA=="], cfg, "prompt", chat=fake_chat)
        assert calls[0]["options"] == {"num_ctx": 8192}

    def test_empty_images_is_unnamed_without_any_call(self):
        calls = []

        def fake_chat(**kwargs):
            calls.append(kwargs)

        cfg = make_config()
        assert identify_event([], cfg, "prompt", chat=fake_chat) == UNNAMED
        assert len(calls) == 0


class TestLoadPromptText:
    """D-08: a missing or empty prompt file fails loudly naming the path —
    it must never silently become an empty prompt."""

    def test_missing_prompt_file_raises_naming_path(self, tmp_path):
        from compactor.config import ConfigError
        from compactor.identify import load_prompt_text

        cfg = make_config()
        cfg.prompt_file = str(tmp_path / "no_such_prompt.txt")
        cfg.config_path = None
        with pytest.raises(ConfigError) as excinfo:
            load_prompt_text(cfg)
        assert "no_such_prompt.txt" in str(excinfo.value)
        assert "not found" in str(excinfo.value).lower()

    def test_empty_prompt_file_raises_naming_path(self, tmp_path):
        from compactor.config import ConfigError
        from compactor.identify import load_prompt_text

        prompt = tmp_path / "empty_prompt.txt"
        prompt.write_text("   \n  ", encoding="utf-8")
        cfg = make_config()
        cfg.prompt_file = str(prompt)
        cfg.config_path = None
        with pytest.raises(ConfigError) as excinfo:
            load_prompt_text(cfg)
        assert "empty_prompt.txt" in str(excinfo.value)
        assert "empty" in str(excinfo.value).lower()

    def test_relative_prompt_file_resolves_against_config_dir(self, tmp_path):
        """A relative prompt_file resolves against the CONFIG FILE's directory,
        not the cwd — so the CLI works from any directory."""
        from compactor.identify import load_prompt_text

        cfg_dir = tmp_path / "cfg"
        cfg_dir.mkdir()
        (cfg_dir / "identify_prompt.txt").write_text("the prompt", encoding="utf-8")
        cfg = make_config()
        cfg.prompt_file = "identify_prompt.txt"
        cfg.config_path = str(cfg_dir / "compactor.json")
        assert load_prompt_text(cfg) == "the prompt"

    def test_absolute_prompt_file_used_as_is(self, tmp_path):
        from compactor.identify import load_prompt_text

        prompt = tmp_path / "abs_prompt.txt"
        prompt.write_text("abs prompt", encoding="utf-8")
        cfg = make_config()
        cfg.prompt_file = str(prompt)
        cfg.config_path = None
        assert load_prompt_text(cfg) == "abs prompt"


class TestGapPurity:
    """GROUP-02: no literal gap value in identify.py or naming.py (same
    source-scan technique as test_seam.py::TestGapConstantPurity)."""

    def test_no_literal_gap_in_identify_or_naming(self):
        for name in ("identify.py", "naming.py"):
            source = (PROJECT_ROOT / "compactor" / name).read_text(encoding="utf-8")
            assert "120" not in source, (
                f"compactor/{name} contains literal '120' — the gap must be "
                "imported as EVENT_GAP_SECONDS (GROUP-02)"
            )
