from burhan.language import (
    detect_language,
    normalize_arabic,
    normalize_english,
    normalize_text,
    tokenize,
)


def test_arabic_normalization_handles_diacritics_tatweel_and_alef_variants():
    assert normalize_arabic("إِسْمُ القِطَّة") == "اسم القطة"
    assert normalize_arabic("آدمـ، أَحْمَد") == "ادم احمد"


def test_arabic_normalization_handles_arabic_indic_digits_and_keyboard_variants():
    assert normalize_arabic("رقم ١٢٣") == "رقم 123"
    assert normalize_arabic("کِتاب ی") == "كتاب ي"


def test_english_normalization_handles_case_unicode_punctuation_and_spacing():
    assert normalize_english("  WHAT’S   The CAT’s name?! ") == "what's the cat's name"


def test_mixed_normalization_preserves_both_scripts_and_shared_tokens():
    assert normalize_text("إِسْمُ القِطَّة — CAT’s name!") == "اسم القطة cat's name"
    assert normalize_text("مرحبا،كيف حالك؟") == "مرحبا كيف حالك"
    assert normalize_text("الرقم ١٢٣ — ID 45") == "الرقم 123 id 45"
    assert tokenize("شو اسم قطتي؟ My cat's name") == [
        "شو", "اسم", "قطتي", "my", "cat's", "name"
    ]


def test_language_detection_distinguishes_arabic_english_mixed_and_undetermined():
    assert detect_language("ما اسم القطة؟") == "ar"
    assert detect_language("What is the cat's name?") == "en"
    assert detect_language("ما اسم قطتي Mishmish") == "mixed"
    assert detect_language("123 !!!") == "und"


def test_script_detection_covers_multiple_writing_systems_without_claiming_language():
    from burhan.language import detect_scripts

    assert detect_scripts("Hello مرحبا") == ["Latin", "Arabic"]
    assert detect_scripts("Привет") == ["Cyrillic"]
    assert detect_scripts("你好") == ["Han"]
    assert detect_scripts("こんにちは") == ["Hiragana"]
    assert detect_scripts("カタカナ") == ["Katakana"]
    assert detect_scripts("안녕하세요") == ["Hangul"]
    assert detect_scripts("नमस्ते") == ["Devanagari"]
    assert detect_scripts("שלום") == ["Hebrew"]
    assert detect_scripts("สวัสดี") == ["Thai"]
    assert detect_scripts("ᎣᏏᏲ") == ["Cherokee"]
    assert detect_scripts("ᠮᠣᠩᠭᠣᠯ") == ["Mongolian"]
    assert detect_scripts("ⴰⵣⵓⵍ") == ["Tifinagh"]
    assert detect_scripts("𞤀𞤣𞤤𞤢𞤥") == ["Adlam"]
    assert detect_scripts("ꔀꔫ") == ["Vai"]
    assert detect_scripts("ꦲꦤ") == ["Javanese"]


def test_language_hint_does_not_mislabel_every_latin_language_as_english():
    assert detect_language("What is the answer?") == "en"
    assert detect_language("¿Cómo estás?") == "und"
    assert detect_language("123 !!!") == "und"


def test_bcp47_tag_normalization_handles_language_script_region_and_extensions():
    from burhan.language import normalize_language_tag

    assert normalize_language_tag("zh_hant_tw") == "zh-Hant-TW"
    assert normalize_language_tag("EN-us") == "en-US"
    assert normalize_language_tag("sr-Latn-RS") == "sr-Latn-RS"
    assert normalize_language_tag("en-US-u-ca-gregory") == "en-US-u-ca-gregory"
    assert normalize_language_tag("de-CH-x-phonebk") == "de-CH-x-phonebk"
    assert normalize_language_tag("x-private-variant") == "x-private-variant"


def test_bcp47_tag_validation_rejects_malformed_and_duplicate_subtags():
    import pytest
    from burhan.language import normalize_language_tag

    for invalid in ("", "e", "en--US", "en-US-u", "en-abcde-abcde", "en-a-foo-a-bar"):
        with pytest.raises(ValueError):
            normalize_language_tag(invalid)
