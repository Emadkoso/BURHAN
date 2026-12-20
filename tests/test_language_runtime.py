import pytest
from burhan.language_runtime import UNIVERSAL_LANGUAGE_INSTRUCTION, UniversalLanguageRuntime, analyze_language

def test_ambiguous_latin_language_is_not_guessed_from_script():
    result = analyze_language("¿Cómo estás?")
    assert result.language_tag == "und"
    assert result.scripts == ("Latin",)
    assert result.source == "script_only"
    assert result.confidence == 0.0

def test_explicit_bcp47_hint_is_normalized():
    result = analyze_language("مرحبا", language_hint="AR_eg")
    assert result.language_tag == "ar-EG"
    assert result.source == "explicit_hint"

def test_provider_returns_language_confidence_and_dialect():
    runtime = UniversalLanguageRuntime(detector=lambda _: {"language_tag":"pt-br","confidence":0.93,"dialect":"Brazilian Portuguese"})
    result = runtime.analyze("E aí, tudo bem?")
    assert result.language_tag == "pt-BR"
    assert result.confidence == 0.93
    assert result.dialect == "Brazilian Portuguese"
    assert result.source == "provider"

def test_provider_pair_and_invalid_confidence():
    assert analyze_language("bonjour", detector=lambda _: ("fr", 0.8)).confidence == 0.8
    with pytest.raises(ValueError):
        analyze_language("hello", detector=lambda _: ("en", 1.1))

def test_policy_covers_code_switching_and_cross_language_memory():
    assert "code-switching" in UNIVERSAL_LANGUAGE_INSTRUCTION
    assert "language-neutral evidence" in UNIVERSAL_LANGUAGE_INSTRUCTION
    assert "rather than guessing" in UNIVERSAL_LANGUAGE_INSTRUCTION

def test_universal_agent_appends_multilingual_policy_to_custom_prompt():
    from burhan import UniversalAgentBrain

    brain = UniversalAgentBrain(model=lambda _: "{}", system_prompt="Custom host policy")
    assert brain.system_prompt.startswith("Custom host policy")
    assert "code-switching" in brain.system_prompt
    assert "language-neutral evidence" in brain.system_prompt
