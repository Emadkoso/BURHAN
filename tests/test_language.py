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
