"""
Shared constants for the techniques app.
"""

# Complexity ordering: E (lowest) → Epic (highest)
# Used for filtering and ordering operations across filters, querysets and schema.
COMPLEXITY_ORDER: dict[str, int] = {
    'E': 1,
    'D': 2,
    'C': 3,
    'B': 4,
    'A': 5,
    'S': 6,
    'SS': 7,
    'Epic': 8,
}

# Normalize user-supplied complexity strings to canonical form.
# Handles common casing variants (e.g. "epic" → "Epic", "ss" → "SS").
COMPLEXITY_ALIASES: dict[str, str] = {
    'epic': 'Epic',
    'ss': 'SS',
    'e': 'E',
    'd': 'D',
    'c': 'C',
    'b': 'B',
    'a': 'A',
    's': 'S',
}


def normalize_complexity(value: str) -> str | None:
    """
    Normalize a user-supplied complexity string to its canonical form.

    Returns the canonical key (e.g. "Epic", "SS", "A") or None if unknown.
    """
    normalized = COMPLEXITY_ALIASES.get(value.lower())
    if normalized is not None:
        return normalized
    # Fallback: upper-case lookup (handles "E", "D", "C", "B", "A", "S" already)
    upper = value.upper()
    if upper in COMPLEXITY_ORDER:
        return upper
    return None
