"""Name sanitization for LLM-returned cat names (IDENT-05 / T-02-04).

The contract pinned here is the one tests/test_naming.py fuzzes:

  sanitize_name(raw) is PURE — no I/O, no logging, no mutation of its input.
  It applies, in this order:
    1. strip the Windows-invalid set < > : " / \\ | * ? and every control
       character in the range 0x00-0x1F (T-02-04);
    2. strip inner parentheses (both '(' and ')') so IDEM-01 marker detection
       stays unambiguous — a label containing parentheses is ALWAYS a
       compactor-written marker, never a detector-written label;
    3. collapse every whitespace run to a single space and trim the ends;
    4. trim trailing dots and trailing spaces (Windows silently strips them on
       write, so the filename on disk would otherwise differ from the LLM's
       answer);
    5. truncate to MAX_NAME_LENGTH (T-02-05) so an unbounded LLM response
       cannot overflow MAX_PATH.

DELIBERATE DEVIATION from the C# analog (ollama-batcher's SanitizeFileName,
which replaces spaces with hyphens): sanitize_name does NOT hyphenate. Spaces
are legal in a Windows filename, the name is a component inside parentheses
rather than a whole filename, and D-10 asks for fidelity to what the model
returned. Collapsing whitespace runs and trimming is the mirror; hyphenation
is not. Do not "fix" this.

Sanitization operates on Unicode code points — not bytes, not grapheme
clusters (IDENT-05 encoding).
"""

# T-02-05: a module-level length cap truncates an unbounded LLM response before
# it reaches the filesystem, keeping the composed filename well inside MAX_PATH.
MAX_NAME_LENGTH = 64

# The Windows-invalid filename set (T-02-04). Control characters 0x00-0x1F are
# stripped separately (they are not in the printable-invalid set).
_WINDOWS_INVALID = set('<>:"/\\|*?')


def sanitize_name(raw: str) -> str:
    """Sanitize an LLM-returned name for use as a filename component.

    PURE: no I/O, no logging, no mutation of the input. Returns the sanitized
    string; a name that sanitizes to the empty string is reported as empty so
    the vote can treat it as an invalid vote (IDENT-05).
    """
    if raw is None:
        return ""
    # 1. strip Windows-invalid chars + control characters 0x00-0x1F.
    out = []
    for ch in raw:
        if ch in _WINDOWS_INVALID:
            continue
        if ord(ch) <= 0x1F:
            continue
        out.append(ch)
    s = "".join(out)
    # 2. strip inner parentheses (IDEM-01 marker unambiguity).
    s = s.replace("(", "").replace(")", "")
    # 3. collapse whitespace runs to a single space and trim the ends.
    s = " ".join(s.split())
    # 4. trim trailing dots and trailing spaces (Windows strips them on write).
    s = s.rstrip(". ")
    # 5. truncate to the length cap (T-02-05).
    return s[:MAX_NAME_LENGTH]
