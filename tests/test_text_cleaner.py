"""Tests for src.utils.text_cleaner."""

from src.utils.text_cleaner import clean_text


def test_empty_string():
    assert clean_text("") == ""
    assert clean_text(None) == ""  # type: ignore[arg-type]


def test_extra_spaces():
    assert clean_text("Hello    world") == "Hello world"


def test_excessive_blank_lines():
    text = "Paragraph one.\n\n\n\nParagraph two."
    cleaned = clean_text(text)
    assert cleaned == "Paragraph one.\n\nParagraph two."


def test_hindi_preservation():
    hindi = "जलवायु  परिवर्तन   एक  गंभीर  समस्या  है।"
    cleaned = clean_text(hindi)
    assert "जलवायु" in cleaned
    assert "परिवर्तन" in cleaned
    assert "समस्या" in cleaned
    # Extra spaces collapsed, meaning unchanged
    assert "  " not in cleaned


def test_english_preservation():
    text = "Climate change  affects  renewable energy."
    cleaned = clean_text(text)
    assert cleaned == "Climate change affects renewable energy."


def test_punctuation_and_numbers():
    text = "In 2024, CO2 levels rose by 1.5%!"
    cleaned = clean_text(text)
    assert "2024" in cleaned
    assert "1.5%" in cleaned
    assert "!" in cleaned
    assert "," in cleaned


def test_control_characters_removed():
    text = "Hello\x00World\x07!"
    cleaned = clean_text(text)
    assert "\x00" not in cleaned
    assert "\x07" not in cleaned
    assert "Hello" in cleaned
    assert "World" in cleaned


def test_non_breaking_space_normalized():
    text = "Machine\u00a0learning"
    assert clean_text(text) == "Machine learning"
