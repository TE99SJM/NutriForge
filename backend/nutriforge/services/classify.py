"""Raw/cooked classification from USDA food descriptions.

Conservative by design: a record is 'raw' or 'cooked' only when its own description says so.
Processing words (canned, dried, frozen) are recorded as the method but do not imply a state.
Each USDA record stays a separate ingredient; NutriForge never merges raw and cooked records.
"""
from __future__ import annotations

import re

COOK_METHODS = [
    "pan-fried", "pan-broiled", "deep-fried", "stir-fried", "oven-roasted", "dry roasted", "dry-roasted",
    "boiled", "roasted", "baked", "broiled", "grilled", "fried", "braised", "stewed", "steamed",
    "microwaved", "simmered", "poached", "scrambled", "toasted", "sauteed", "smoked", "barbecued",
    "rotisserie", "heated", "hard-boiled", "hard-cooked", "cooked",
]
PROCESS_WORDS = ["canned", "dried", "dehydrated", "frozen", "freeze-dried", "pickled", "cured", "fermented",
                 "unprepared", "prepared"]
_RAW = re.compile(r"\braw\b", re.I)


def _find(words, text):
    found = []
    for w in words:
        if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", text):
            found.append(w)
    return found


def classify(description: str) -> tuple[str, str | None]:
    """Return (state, method) where state is raw | cooked | unknown."""
    text = description.lower()
    cooked = [m for m in _find(COOK_METHODS, text)]
    # 'hard-boiled' contains 'boiled'; keep the most specific label first and drop substrings
    cooked = [m for m in cooked if not any(m != o and m in o for o in cooked)]
    process = _find(PROCESS_WORDS, text)
    if "unprepared" in process and "prepared" in process:
        process.remove("prepared")
    is_raw = bool(_RAW.search(text))
    methods = [m for m in cooked if m != "cooked"] + process
    method = ", ".join(methods) if methods else None
    if cooked and not is_raw:
        return "cooked", method
    if is_raw and not cooked:
        return "raw", method
    if is_raw and cooked:
        # e.g. 'raw and cooked' composites or 'cooked, from raw' -- do not guess
        return "unknown", method
    return "unknown", method
