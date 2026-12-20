"""Unicode-aware text utilities and conservative language hints.

Script detection is distinct from language identification: many languages
share a script, and text may mix scripts or languages. This module does not
claim universal language identification or semantic understanding.
"""
from __future__ import annotations

import re
import unicodedata
from typing import List, Tuple

ARABIC_RANGES = (
    (0x0600, 0x06FF), (0x0750, 0x077F), (0x08A0, 0x08FF),
    (0xFB50, 0xFDFF), (0xFE70, 0xFEFF),
)

_SCRIPT_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("LATIN ", "Latin"), ("ARABIC ", "Arabic"),
    ("CYRILLIC ", "Cyrillic"), ("GREEK ", "Greek"),
    ("HEBREW ", "Hebrew"), ("DEVANAGARI ", "Devanagari"),
    ("BENGALI ", "Bengali"), ("GURMUKHI ", "Gurmukhi"),
    ("GUJARATI ", "Gujarati"), ("ORIYA ", "Odia"),
    ("TAMIL ", "Tamil"), ("TELUGU ", "Telugu"),
    ("KANNADA ", "Kannada"), ("MALAYALAM ", "Malayalam"),
    ("SINHALA ", "Sinhala"), ("THAI ", "Thai"), ("LAO ", "Lao"),
    ("TIBETAN ", "Tibetan"), ("MYANMAR ", "Myanmar"),
    ("KHMER ", "Khmer"), ("ETHIOPIC ", "Ethiopic"),
    ("ARMENIAN ", "Armenian"), ("GEORGIAN ", "Georgian"),
    ("SYRIAC ", "Syriac"), ("THAANA ", "Thaana"),
    ("CHEROKEE ", "Cherokee"),
    ("CANADIAN SYLLABICS ", "Canadian_Aboriginal"),
    ("HIRAGANA ", "Hiragana"), ("KATAKANA ", "Katakana"),
    ("HANGUL ", "Hangul"), ("CJK ", "Han"),
    ("IDEOGRAPHIC ", "Han"), ("YI ", "Yi"),
    ("MONGOLIAN ", "Mongolian"), ("NKO ", "Nko"),
    ("TIFINAGH ", "Tifinagh"), ("VAI ", "Vai"),
    ("BAMUM ", "Bamum"), ("ADLAM ", "Adlam"),
    ("OL CHIKI ", "Ol_Chiki"), ("SUNDANESE ", "Sundanese"),
    ("BALINESE ", "Balinese"), ("JAVANESE ", "Javanese"),
    ("LISU ", "Lisu"), ("TAI THAM ", "Tai_Tham"),
    ("TAI VIET ", "Tai_Viet"), ("NEW TAI LUE ", "New_Tai_Lue"),
    ("BUGINESE ", "Buginese"), ("BATAK ", "Batak"),
    ("REJANG ", "Rejang"), ("CHAM ", "Cham"),
    ("MEETEI MAYEK ", "Meetei_Mayek"), ("LEPCHA ", "Lepcha"),
    ("SAURASHTRA ", "Saurashtra"), ("KAYAH LI ", "Kayah_Li"),
    ("PAHAWH HMONG ", "Pahawh_Hmong"), ("MIAO ", "Miao"),
    ("BRAHMI ", "Brahmi"), ("KAITHI ", "Kaithi"),
    ("SHARADA ", "Sharada"), ("SIDDHAM ", "Siddham"),
    ("GRANTHA ", "Grantha"), ("NEWA ", "Newa"),
    ("TIRHUTA ", "Tirhuta"), ("MODI ", "Modi"),
    ("TAKRI ", "Takri"), ("AHOM ", "Ahom"),
    ("WARANG CITI ", "Warang_Citi"), ("GUNJALA GONDI ", "Gunjala_Gondi"),
    ("MASARAM GONDI ", "Masaram_Gondi"), ("MRO ", "Mro"),
    ("PAU CIN HAU ", "Pau_Cin_Hau"), ("DOGRA ", "Dogra"),
    ("NANDINAGARI ", "Nandinagari"), ("ZANABAZAR SQUARE ", "Zanabazar_Square"),
    ("SOYOMBO ", "Soyombo"), ("KHUDAWADI ", "Khudawadi"),
    ("MULTANI ", "Multani"), ("MAHAJANI ", "Mahajani"),
    ("KHOJKI ", "Khojki"), ("KAWI ", "Kawi"),
    ("NAG MUNDARI ", "Nag_Mundari"), ("TULU-TIGALARI ", "Tulu_Tigalari"),
    ("TANGSA ", "Tangsa"), ("BHAIKSUKI ", "Bhaiksuki"),
    ("DIVES AKURU ", "Dives_Akuru"), ("HANIFI ROHINGYA ", "Hanifi_Rohingya"),
    ("OSAGE ", "Osage"), ("VITHKUQI ", "Vithkuqi"),
    ("ELBASAN ", "Elbasan"), ("TODHRI ", "Todhri"),
    ("GARAY ", "Garay"),
)

_ARABIC_TRANSLATION = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ؤ": "و", "ئ": "ي", "ى": "ي",
    "ک": "ك", "ڪ": "ك", "ی": "ي", "ے": "ي",
})
_ARABIC_LANGUAGE_MARKERS = {
    "ما", "من", "في", "على", "هذا", "هذه", "هو", "هي",
    "شو", "ايش", "كيف", "اسم", "مرحبا", "القطة", "قطتي",
}
_ENGLISH_LANGUAGE_MARKERS = {
    "the", "is", "what", "where", "who", "when", "why", "how",
    "my", "your", "cat", "name", "hello", "and", "or", "of",
    "to", "a", "an", "i", "you", "we", "it", "are", "was",
    "do", "does",
}


def _is_arabic_char(char: str) -> bool:
    point = ord(char)
    return any(start <= point <= end for start, end in ARABIC_RANGES)


def detect_scripts(text: str) -> List[str]:
    """Return observed Unicode scripts in first-seen order, not languages."""
    if not isinstance(text, str) or not text:
        return []
    found, seen = [], set()
    for char in text:
        if not char.isalpha():
            continue
        name = unicodedata.name(char, "")
        script = next(
            (label for prefix, label in _SCRIPT_PREFIXES
             if name.startswith(prefix)),
            None,
        )
        if script and script not in seen:
            seen.add(script)
            found.append(script)
    return found


def detect_language(text: str) -> str:
    """Conservative Arabic/English hint: ar, en, mixed-script, or und.

    'mixed' means both Arabic and Latin scripts occur; it does not assert
    that both languages were identified. Unsupported/ambiguous text returns
    'und' rather than labeling every Latin-script language as English.
    """
    if not isinstance(text, str) or not text:
        return "und"
    scripts = set(detect_scripts(text))
    has_arabic, has_latin = "Arabic" in scripts, "Latin" in scripts
    if has_arabic and has_latin:
        return "mixed"
    words = set(tokenize(text))
    if has_arabic and words.intersection(_ARABIC_LANGUAGE_MARKERS):
        return "ar"
    if has_latin and words.intersection(_ENGLISH_LANGUAGE_MARKERS):
        return "en"
    return "und"


def normalize_language_tag(tag: str) -> str:
    """Validate a practical BCP 47 subset and normalize subtag casing.

    Syntax is checked without consulting the IANA registry or resolving
    deprecated aliases. Language/script/region casing follows BCP 47 style.
    """
    if not isinstance(tag, str):
        raise TypeError("language tag must be a string")
    value = tag.strip().replace("_", "-")
    if not value or len(value) > 255:
        raise ValueError("invalid language tag length")
    parts = value.split("-")
    if any(not p or not p.isascii() or not p.isalnum() for p in parts):
        raise ValueError("invalid language tag subtag")
    if parts[0].lower() == "x":
        if len(parts) < 2 or any(not 1 <= len(p) <= 8 for p in parts[1:]):
            raise ValueError("private-use tag requires one or more subtags")
        return "-".join(["x"] + [p.lower() for p in parts[1:]])

    language = parts[0]
    if not language.isalpha() or not 2 <= len(language) <= 8:
        raise ValueError("invalid primary language subtag")
    result, i = [language.lower()], 1

    if len(language) <= 3:
        count = 0
        while (i < len(parts) and len(parts[i]) == 3
               and parts[i].isalpha() and count < 3):
            result.append(parts[i].lower())
            i += 1
            count += 1
    if i < len(parts) and len(parts[i]) == 4 and parts[i].isalpha():
        result.append(parts[i].title())
        i += 1
    if i < len(parts) and (
        (len(parts[i]) == 2 and parts[i].isalpha())
        or (len(parts[i]) == 3 and parts[i].isdigit())
    ):
        result.append(parts[i].upper())
        i += 1

    variants = set()
    while i < len(parts):
        p = parts[i]
        if not ((5 <= len(p) <= 8) or (len(p) == 4 and p[0].isdigit())):
            break
        p = p.lower()
        if p in variants:
            raise ValueError("duplicate variant subtag")
        variants.add(p)
        result.append(p)
        i += 1

    extensions = set()
    while i < len(parts) and len(parts[i]) == 1 and parts[i].lower() != "x":
        singleton = parts[i].lower()
        if singleton in extensions:
            raise ValueError("duplicate extension singleton")
        extensions.add(singleton)
        result.append(singleton)
        i += 1
        start = i
        while i < len(parts) and 2 <= len(parts[i]) <= 8:
            result.append(parts[i].lower())
            i += 1
        if i == start:
            raise ValueError("extension singleton requires a value")

    if i < len(parts) and parts[i].lower() == "x":
        result.append("x")
        i += 1
        start = i
        while i < len(parts) and 1 <= len(parts[i]) <= 8:
            result.append(parts[i].lower())
            i += 1
        if i == start:
            raise ValueError("private-use singleton requires a value")
    if i != len(parts):
        raise ValueError("invalid or unsupported language tag structure")
    return "-".join(result)


def normalize_arabic(text: str) -> str:
    """Normalize common Arabic orthographic variants without stemming words."""
    value = unicodedata.normalize("NFKC", str(text)).translate(_ARABIC_TRANSLATION)
    output = []
    for char in value:
        category = unicodedata.category(char)
        if char == "\u0640" or category in {"Mn", "Me"}:
            continue
        output.append(char)
    value = "".join(output)
    value = re.sub(r"[\u0660-\u0669]", lambda m: str(ord(m.group()) - 0x0660), value)
    value = re.sub(r"[\u06F0-\u06F9]", lambda m: str(ord(m.group()) - 0x06F0), value)
    value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def normalize_english(text: str) -> str:
    """Normalize case, compatibility forms, punctuation, and spacing."""
    value = unicodedata.normalize("NFKC", str(text)).casefold()
    value = value.replace("’", "'").replace("‘", "'")
    value = re.sub(r"[^\w']+", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def normalize_text(text: str) -> str:
    """Normalize Arabic/English or mixed-script text without translating it."""
    if not isinstance(text, str):
        return ""
    value = unicodedata.normalize("NFKC", text)
    chars = []
    for char in value:
        if not _is_arabic_char(char):
            chars.append(char)
            continue
        category = unicodedata.category(char)
        if char == "\u0640" or category in {"Mn", "Me"}:
            continue
        chars.append(normalize_arabic(char) if char.isalpha() or char.isdigit()
                     else " ")
    value = "".join(chars).casefold().replace("’", "'").replace("‘", "'")
    value = re.sub(r"[^\w']+", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()


def tokenize(text: str) -> List[str]:
    """Return deterministic Unicode word tokens after shared normalization."""
    return re.findall(r"[^\W_]+(?:'[^\W_]+)?", normalize_text(text),
                      flags=re.UNICODE)


__all__ = [
    "detect_language", "detect_scripts", "normalize_language_tag",
    "normalize_arabic", "normalize_english", "normalize_text", "tokenize",
]
