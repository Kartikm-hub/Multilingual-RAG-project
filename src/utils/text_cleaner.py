"""
Light text cleaning for PDF extracts.

Goals:
  - Make whitespace consistent for chunking.
  - Remove junk control characters.
  - NEVER damage Hindi (Devanagari) or English meaning.

Unicode choice: NFC normalization
  NFC (Normalization Form Composed) rewrites characters into a standard
  composed form. Example: some accented letters that are stored as
  "base letter + combining mark" become a single character.

  Why this is safe here:
  - It does not translate or transliterate text.
  - It does not strip Devanagari letters.
  - It only unifies equivalent Unicode representations so the same word
    looks the same later when we embed and compare strings.
"""

from __future__ import annotations

import re
import unicodedata


# Keep newline and tab; drop other C0/C1 control characters.
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
# Collapse runs of spaces/tabs (but handle newlines separately).
_SPACES = re.compile(r"[ \t]+")
# Collapse 3+ blank lines down to a single blank line (two newlines).
_BLANK_LINES = re.compile(r"\n{3,}")


def clean_text(text: str) -> str:
    """
    Clean extracted PDF text without changing its meaning.

    Steps:
      1. Treat None/empty as empty string.
      2. Apply NFC Unicode normalization.
      3. Remove unsafe control characters.
      4. Normalize spaces/tabs on each line.
      5. Reduce excessive blank lines.
      6. Strip leading/trailing whitespace on the whole string.
    """
    if text is None:
        return ""

    if not isinstance(text, str):
        text = str(text)

    if text == "":
        return ""

    # NFC keeps Hindi/English readable and comparable
    normalized = unicodedata.normalize("NFC", text)

    # Non-breaking spaces often appear in PDF extracts; treat as normal spaces
    normalized = normalized.replace("\u00a0", " ")

    # Remove control chars that often appear as PDF artifacts
    normalized = _CONTROL_CHARS.sub("", normalized)

    # Clean each line's horizontal whitespace, keep line structure
    lines = normalized.split("\n")
    cleaned_lines = [_SPACES.sub(" ", line).strip() for line in lines]
    joined = "\n".join(cleaned_lines)

    # Too many blank lines -> one blank line between paragraphs
    joined = _BLANK_LINES.sub("\n\n", joined)

    return joined.strip()
