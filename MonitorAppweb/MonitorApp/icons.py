"""Icon resolution for display — pure functions, no I/O, no side effects.

WHY: the four roster cats (DOGE, PUMPKIN, FLUFFY, EARL GRAY) could not be told
apart in the timeline: every cat matched /cat|persian|tabby|kitten/ and collapsed
to a single orange-cat emoji, and Unicode has no gray-cat glyph for the two gray
cats (EARL GRAY vs FLUFFY) the user most needs to separate. Real SVG assets plus
a name->icon mapping the web app consults is the only way to differentiate them.

This module is the pure, side-effect-free core of that mapping, mirroring
species.py: it parses the OUTPUT of normalize_animal_label (what /api/events
passes as `animal`) and returns an icon FILENAME (relative to MonitorApp/icons/)
or None. It performs no file reads and no network calls; app.py owns the config
load (import-safely) and the HTTP serving. Keeping the helpers pure means they
are trivially testable and cannot crash an import.

The mapping itself lives in icon_map.json (single source of truth, editable
without a code change); the GENERIC_CAT_ICON constant is the code-side fallback
for any cat whose name is not configured.
"""

from MonitorApp.species import extract_species

# Fallback icon filename for ANY cat whose name is not in icon_map.json
# (cat (UnNamed), a legacy bare "cat", or an unconfigured future name such as
# "MITZI"). Resolved in code rather than as an icon_map.json key so the generic
# fallback cannot be accidentally deleted by editing the config.
GENERIC_CAT_ICON = "cat-generic.svg"


def extract_name(label):
    """Extract the given name from a normalized event label.

    Args:
        label: The normalized animal label (output of normalize_animal_label).
               Examples: "cat (FLUFFY)", "opossum (No Name)", "cat"

    Returns:
        The text inside the FIRST parenthesis pair, whitespace-stripped, or ""
        when the label is empty, has no "(", starts with "(", or has an unclosed
        "(" (defensive guards mirroring extract_species). Case is PRESERVED —
        the caller lowercases before consulting icon_map.

    Examples:
        >>> extract_name("cat (FLUFFY)")
        'FLUFFY'
        >>> extract_name("cat (Mr Whiskers)")
        'Mr Whiskers'
        >>> extract_name("cat (EARL GRAY)")
        'EARL GRAY'
        >>> extract_name("cat")
        ''
        >>> extract_name("cat (UnNamed)")
        'UnNamed'
        >>> extract_name("opossum (No Name)")
        'No Name'
        >>> extract_name("cat (name) (extra)")
        'name'
        >>> extract_name("")
        ''
        >>> extract_name("(MrWhiskers)")
        ''
    """
    # Defensive guards mirroring extract_species: empty, no paren, leading paren
    if not label or '(' not in label:
        return ""
    if label.startswith('('):
        return ""

    rest = label.split('(', 1)[1]
    # Unclosed parenthesis: nothing well-formed to extract
    if ')' not in rest:
        return ""

    return rest.split(')', 1)[0].strip()


def resolve_icon(label, icon_map):
    """Resolve an event label to an icon FILENAME (relative to icons/), or None.

    Args:
        label: The normalized animal label (e.g. "cat (FLUFFY)", "opossum").
        icon_map: Mapping of LOWERCASED cat name -> icon filename, as loaded
                  from icon_map.json ({} when the config is missing/corrupt).

    Returns:
        An icon filename (str) or None. In order:
        1. A non-empty lowercased name that is a key in icon_map -> that entry
           (a configured roster cat gets its dedicated SVG).
        2. Otherwise, if the species prefix lowercases to "cat" -> GENERIC_CAT_ICON
           (UnNamed, legacy bare "cat", or an unconfigured name).
        3. Otherwise -> None (a non-cat species: the template's opossum-image /
           emoji fallback handles it).

    Examples (with icon_map = {"doge": "doge.svg", "pumpkin": "pumpkin.svg",
                               "fluffy": "fluffy.svg", "earl gray": "earl-gray.svg"}):
        >>> resolve_icon("cat (FLUFFY)", icon_map)
        'fluffy.svg'
        >>> resolve_icon("cat (EARL GRAY)", icon_map)
        'earl-gray.svg'
        >>> resolve_icon("cat (UnNamed)", icon_map)
        'cat-generic.svg'
        >>> resolve_icon("cat", icon_map)
        'cat-generic.svg'
        >>> resolve_icon("cat (MITZI)", icon_map)
        'cat-generic.svg'
        >>> resolve_icon("opossum (No Name)", icon_map) is None
        True
    """
    name = extract_name(label).lower()
    if name and icon_map and name in icon_map:
        return icon_map[name]

    if extract_species(label).lower() == "cat":
        return GENERIC_CAT_ICON

    return None