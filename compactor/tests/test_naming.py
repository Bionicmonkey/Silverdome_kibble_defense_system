"""Sanitizer contract tests for compactor.naming.sanitize_name (IDENT-05).

The semantics pinned here are the contract the vote and the filename compose
against:
  - every Windows-invalid character < > : " / \\ | * ? is stripped
  - control characters 0x00-0x1F are stripped
  - inner parentheses are stripped (IDEM-01 marker unambiguity)
  - trailing dots and trailing spaces are trimmed (Windows strips them on write)
  - whitespace runs collapse to a single space
  - a name that sanitizes to the empty string is reported as empty (invalid vote)
  - the length cap truncates an over-long name to MAX_NAME_LENGTH
  - the function does NOT hyphenate spaces (deliberate deviation from the C#
    analog — ollama-batcher's SanitizeFileName replaces spaces with hyphens;
    spaces are legal in a Windows filename and D-10 asks for fidelity)

sanitize_name is PURE: no I/O, no logging, no mutation of its input.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
_MONITORAPPWEB = PROJECT_ROOT.parent / "MonitorAppweb"
if (_MONITORAPPWEB / "MonitorApp").is_dir():
    sys.path.insert(0, str(_MONITORAPPWEB))

from compactor.naming import MAX_NAME_LENGTH, sanitize_name


class TestWindowsInvalidChars:
    """T-02-04: every Windows-invalid filename character is stripped."""

    def test_each_invalid_char_stripped(self):
        for ch in '<>:"/\\|*?':
            result = sanitize_name(f"Mr{ch}Whiskers")
            assert ch not in result, f"invalid char {ch!r} must be stripped"
            assert result == "MrWhiskers"

    def test_all_invalid_chars_at_once(self):
        assert sanitize_name('<>:"/\\|*?') == ""

    def test_control_chars_stripped(self):
        """Control characters 0x00-0x1F are stripped (IDENT-05 encoding)."""
        raw = "Mr" + "".join(chr(c) for c in range(0x00, 0x20)) + "Whiskers"
        assert sanitize_name(raw) == "MrWhiskers"

    def test_control_chars_interleaved(self):
        assert sanitize_name("a\x00b\x1fc") == "abc"


class TestInnerParentheses:
    """IDEM-01: a sanitized name can never introduce a marker."""

    def test_inner_parens_stripped(self):
        assert sanitize_name("Mr(Whiskers)") == "MrWhiskers"

    def test_parens_never_survive(self):
        """A sanitized name can never contain parentheses — marker detection
        stays unambiguous (a label with '(' is always a compactor marker)."""
        for raw in ["(cat)", "a(b)c", "((nested))", ")", "("]:
            assert "(" not in sanitize_name(raw)
            assert ")" not in sanitize_name(raw)


class TestWhitespaceAndTrailing:
    """Whitespace collapse, trailing dot/space trim (Windows strips them)."""

    def test_whitespace_runs_collapse(self):
        assert sanitize_name("Mr   Whiskers\t\n the  Third") == "Mr Whiskers the Third"

    def test_trailing_dots_trimmed(self):
        assert sanitize_name("Whiskers...") == "Whiskers"

    def test_trailing_spaces_trimmed(self):
        assert sanitize_name("Whiskers   ") == "Whiskers"

    def test_trailing_dot_space_combo_trimmed(self):
        assert sanitize_name("Whiskers. ") == "Whiskers"

    def test_leading_whitespace_trimmed(self):
        assert sanitize_name("   Whiskers") == "Whiskers"


class TestNoHyphenation:
    """DELIBERATE DEVIATION from the C# analog: spaces survive.

    ollama-batcher's SanitizeFileName replaces spaces with hyphens.
    sanitize_name does NOT — spaces are legal in a Windows filename, the name
    is a component inside parentheses, and D-10 asks for fidelity to what the
    model returned. Do not "fix" this.
    """

    def test_space_survives(self):
        assert sanitize_name("Mr Whiskers") == "Mr Whiskers"

    def test_no_hyphens_introduced(self):
        result = sanitize_name("Mr Whiskers")
        assert "-" not in result


class TestEmptyAndCap:
    """Empty-after-sanitize is an invalid vote; the length cap truncates."""

    def test_empty_after_sanitize_is_empty(self):
        """A name that sanitizes to the empty string is reported as empty so
        the vote can treat it as an invalid vote (IDENT-05)."""
        assert sanitize_name("") == ""
        assert sanitize_name("<<<>>>") == ""
        assert sanitize_name("...") == ""
        assert sanitize_name("   ") == ""

    def test_length_cap_truncates(self):
        """T-02-05: an unbounded LLM response cannot overflow MAX_PATH."""
        raw = "A" * (MAX_NAME_LENGTH * 3)
        result = sanitize_name(raw)
        assert len(result) == MAX_NAME_LENGTH

    def test_length_cap_allows_exact_max(self):
        raw = "B" * MAX_NAME_LENGTH
        assert sanitize_name(raw) == raw

    def test_purity_no_mutation_of_input(self):
        """sanitize_name does not mutate its input (strings are immutable, but
        the contract is pinned: same input -> same output, no side effects)."""
        raw = "Mr  Whiskers."
        first = sanitize_name(raw)
        second = sanitize_name(raw)
        assert first == second == "Mr Whiskers"
        assert raw == "Mr  Whiskers."
