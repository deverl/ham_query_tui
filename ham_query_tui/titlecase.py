"""Title-case license text the way Ham Radio Lookup does."""

from __future__ import annotations

SMALL_WORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "as",
        "at",
        "but",
        "by",
        "for",
        "in",
        "nor",
        "of",
        "on",
        "or",
        "the",
        "to",
        "via",
    }
)
PRESERVED = frozenset({"PO", "RR", "HC", "NE", "NW", "SE", "SW"})


def apply_title_case(value: str) -> str:
    words = value.split()
    if not words:
        return ""
    last = len(words) - 1
    return " ".join(
        _format(word, is_edge=index == 0 or index == last) for index, word in enumerate(words)
    )


def _format(word: str, is_edge: bool) -> str:
    upper = word.upper()
    if upper in PRESERVED:
        return upper
    cased = _title_case_word(word)
    if not is_edge and cased.lower() in SMALL_WORDS:
        return cased.lower()
    return cased


def _title_case_word(word: str) -> str:
    result: list[str] = []
    capitalize_next = True
    for character in word:
        if character in "-/'’":
            result.append(character)
            capitalize_next = True
            continue
        if character.isalpha():
            result.append(character.upper() if capitalize_next else character.lower())
            capitalize_next = False
        else:
            result.append(character)
    return "".join(result)
