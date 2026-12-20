"""Deterministic, dependency-free text normalization for Arabic and English.

This module normalizes orthographic variation; it does not translate text or
claim to understand every dialect. Semantic interpretation remains a separate
retrieval/model responsibility.
"""
from __future__ import annotations

import re
import unicodedata
from typing import List

ARABIC_RANGES = (
    (0x0600, 0x06FF),
    (0x0750, 0x077F),
    (0x08A0, 0x08FF),
    (0xFB50, 0xFDFF),
    (0xFE70, 0xFEFF),
)

_ARABIC_TRANSLATION = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ؤ": "و", "ئ": "ي", "ى": "ي",
    "ک": "ك", "ڪ": "ك", "ی": "ي", "ے": "ي",
})


def _is_arabic_char(char: str) -> bool:
    point = ord(char)
    return any(start <= point <= end for start, end in ARABIC_RANGES)


def detect_language(text: str) -> str:
    """Return 'ar', 'en', 'mixed', or 'und' from letter-script evidence."""
    if not isinstance(text, str) or not text:
        return "und"
    arabic = latin = 0
    for char in text:
        if not char.isalpha():
            continue
        if _is_arabic_char(char):
            arabic += 1
        elif "LATIN" in unicodedata.name(char, ""):
            latin += 1
    if arabic and latin:
        return "mixed"
    if arabic:
        return "ar"
    if latin:
        return "en"
    return "und"


def normalize_arabic(text: str) -> str:
    """Normalize common Arabic orthographic variants without stemming words."""
    value = unicodedata.normalize("NFKC", str(text)).translate(_ARABIC_TRANSLATION)
    output = []
    for char in value:
        category = unicodedata.category(char)
        # Remove tashkeel, Quranic combining marks, and tatweel.
        if char == "\u0640" or category in {"Mn", "Me"}:
            continue
        output.append(char)
    value = "".join(output)
    value = re.sub(r"[\u0660-\u0669]", lambda m: str(ord(m.group()) - 0x0660), value)
    value = re.sub(r"[\u06F0-\u06F9]", lambda m: str(ord(m.group()) - 0x06F0), value)
    value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def normalize_english(text: str) -> str:
    """Normalize English case, compatibility forms, punctuation, and spacing."""
    value = unicodedata.normalize("NFKC", str(text)).casefold()
    value = value.replace("’", "'").replace("‘", "'")
    value = re.sub(r"[^\w']+", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def normalize_text(text: str) -> str:
    """Normalize Arabic/English or mixed-script text without translating it."""
    if not isinstance(text, str):
        return ""
    value = unicodedata.normalize("NFKC", text)
    normalized_chars = []
    for char in value:
        if not _is_arabic_char(char):
            normalized_chars.append(char)
            continue
        category = unicodedata.category(char)
        if char == "\\u0640" or category in {"Mn", "Me"}:
            continue
        if char.isalpha() or char.isdigit():
            normalized_chars.append(normalize_arabic(char))
        else:
            # Arabic punctuation must remain a token boundary in mixed text.
            normalized_chars.append(" ")
    value = "".join(normalized_chars)
    # Run English-safe cleanup after Arabic normalization; Unicode letters
    # remain intact, so mixed-language tokens are preserved.
    value = value.casefold().replace("’", "'").replace("‘", "'")
    value = re.sub(r"[^\w']+", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def tokenize(text: str) -> List[str]:
    """Return deterministic Unicode word tokens after shared normalization."""
    normalized = normalize_text(text)
    return re.findall(r"[^\W_]+(?:'[^\W_]+)?", normalized, flags=re.UNICODE)


__all__ = [
    "detect_language", "normalize_arabic", "normalize_english",
    "normalize_text", "tokenize",
]
