"""Translate grounded answer text locally between English and Hindi."""

import re
import unicodedata
from collections import Counter
from functools import cache, lru_cache
from pathlib import Path
from threading import Lock

from src.utils.language import detect_language


MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "nllb-200-distilled-600M"
LANGUAGE_CODES = {"en": "eng_Latn", "hi": "hin_Deva"}
NUMBERS = re.compile(r"\d+(?:[.,:]\d+)*")
TIME_SEPARATOR = re.compile(r"(?<=\d)\s*:\s*(?=\d)")
_translation_lock = Lock()


def _numbers(text):
    # Group separators and ASCII versus Devanagari digits do not change a value.
    normalized = "".join(str(unicodedata.decimal(char)) if char.isdecimal() else char for char in text)
    return Counter(number.replace(",", "") for number in NUMBERS.findall(normalized))


@cache
def _load_translator(directory):
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True)
    model = AutoModelForSeq2SeqLM.from_pretrained(directory, local_files_only=True).eval()
    return tokenizer, model


@lru_cache(maxsize=256)
def _cached_translation(lines, source_language, target_language):
    import torch

    with _translation_lock, torch.inference_mode():
        tokenizer, model = _load_translator(MODEL_DIR)
        tokenizer.src_lang = LANGUAGE_CODES[source_language]
        inputs = tokenizer(list(lines), return_tensors="pt", padding=True)
        target_id = tokenizer.convert_tokens_to_ids(LANGUAGE_CODES[target_language])
        tokens = model.generate(**inputs, forced_bos_token_id=target_id, max_new_tokens=128, num_beams=2)
        return [TIME_SEPARATOR.sub(":", text) for text in tokenizer.batch_decode(tokens, skip_special_tokens=True)]


def _translate(lines, source_language, target_language):
    return _cached_translation(tuple(lines), source_language, target_language)


def answer_in_language(answer, target_language):
    """Preserve the source wording if a translation is unavailable or alters numbers."""
    source_language = detect_language(answer)
    if source_language == target_language or not any(char.isalpha() for char in answer):
        return answer

    if not (MODEL_DIR / "pytorch_model.bin").is_file():
        return answer

    lines = answer.splitlines()
    try:
        translated = _translate(lines, source_language, target_language)
    except (ImportError, OSError, RuntimeError, ValueError):
        return answer
    if len(lines) != len(translated):
        return answer
    if any(
        not result.strip() or detect_language(result) != target_language or _numbers(original) != _numbers(result)
        for original, result in zip(lines, translated, strict=True)
    ):
        return answer
    return "\n".join(
        re.sub(r"\bscoreboard\b", "marksheet", result.strip(), flags=re.IGNORECASE)
        if target_language == "en" and "अंकतालिका" in original and "परीक्षा" in original else result.strip()
        for original, result in zip(lines, translated, strict=True)
    )
