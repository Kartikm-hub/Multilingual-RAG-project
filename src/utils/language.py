"""
Simple language helpers for Hindi vs English.

This is NOT perfect language detection. It is a practical rule set for
this project where documents are known to be Hindi or English.
"""

from __future__ import annotations

import re

# Devanagari block used by Hindi
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_LATIN_LETTER = re.compile(r"[A-Za-z]")
_ANSWER_LANGUAGE = re.compile(
    r"[,;]?\s+(?:(?:please\s+)?(?:answer|reply|respond)\s+in\s+(Hindi|English)"
    r"|(?:जवाब|उत्तर)\s+(हिंदी|हिन्दी|अंग्रेज़ी|अंग्रेजी)\s+में\s+(?:दीजिए|दें))[.!।]?\s*$",
    re.IGNORECASE,
)


def split_answer_language(question: str) -> tuple[str, str | None]:
    """Remove a trailing output-language instruction before passage retrieval."""
    match = _ANSWER_LANGUAGE.search(question)
    if not match:
        return question, None
    requested = (match.group(1) or match.group(2)).casefold()
    language = "hi" if requested in {"hindi", "हिंदी", "हिन्दी"} else "en"
    return question[:match.start()].rstrip(), language


def detect_language(text: str = "", document_name: str = "") -> str:
    """
    Return "hi" or "en" using filename hints, then character counts.

    Priority:
      1. Filename contains hindi / english / _hi / _en
      2. Compare Devanagari vs Latin letter counts in the text
      3. Default to "en"
    """
    name = (document_name or "").lower()

    if "hindi" in name or name.startswith("hi_") or "_hi." in name or name.endswith("_hi.pdf"):
        return "hi"
    if "english" in name or name.startswith("en_") or "_en." in name or name.endswith("_en.pdf"):
        return "en"

    sample = text or ""
    devanagari_count = len(_DEVANAGARI.findall(sample))
    latin_count = len(_LATIN_LETTER.findall(sample))

    if devanagari_count == 0 and latin_count == 0:
        return "en"
    if devanagari_count >= latin_count:
        return "hi"
    return "en"
