"""Species derivation for display — pure function, no imports, no side effects.

WHY: Phase 2 put 2,528 marked files on disk (e.g. `cat (PUMPKIN)`); the web app
must show them with the right icon and full label without hurting grouping or
legacy `<species>` display (WEB-01, WEB-02). Species is a derived, per-request
additive API field — never a second stored identity. Grouping and display
identity remain the full label (D-01, Phase 2 D-09: named events are their own
clusters via strict full-label equality).

This module is the server-side source of truth for species extraction (D-02).
It parses the OUTPUT of normalize_animal_label (what /api/events passes as
`animal`); it does not call normalize itself (single responsibility, pure
string function). No imports needed — keep it that way.
"""


def extract_species(label):
    """Extract the species prefix from an event label.

    Args:
        label: The normalized animal label (output of normalize_animal_label).
               Examples: "cat", "cat (Mr Whiskers)", "opossum (No Name)"

    Returns:
        The species prefix (portion before the first parenthesis, stripped),
        or the label unchanged if no parenthesis is present (WEB-01 additive
        guarantee for legacy labels).

    Contract (D-01, D-02):
        - If the label contains no `(` character: return the label UNCHANGED
          (verbatim, no strip) — the WEB-01 additive guarantee for legacy labels.
        - If the label starts with `(` (empty species prefix — the compactor
          never produces this): return the label UNCHANGED (defensive guard).
        - Otherwise: return the portion before the FIRST `(` with ends stripped.
          i.e. `label.split("(", 1)[0].strip()`. Case is PRESERVED
          (`CAT (WHISKERS)` -> `CAT`), mirroring normalize_animal_label's
          case-preservation convention (D-10: display tolerates any casing;
          the JS consumers lowercase).

    Examples:
        >>> extract_species("cat")
        'cat'
        >>> extract_species("cat (Mr Whiskers)")
        'cat'
        >>> extract_species("CAT (WHISKERS)")
        'CAT'
        >>> extract_species("opossum (No Name)")
        'opossum'
        >>> extract_species("(MrWhiskers)")
        '(MrWhiskers)'
        >>> extract_species("")
        ''
    """
    # Defensive guard: empty string or no parenthesis -> return unchanged
    if not label or '(' not in label:
        return label

    # Defensive guard: starts with parenthesis (empty species prefix)
    if label.startswith('('):
        return label

    # Extract prefix before first parenthesis, strip whitespace
    return label.split('(', 1)[0].strip()