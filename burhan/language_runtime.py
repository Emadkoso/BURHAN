"""Language-neutral interaction policy and pluggable language identification.

Language identification is conservative: script detection is not language detection.
An optional host provider supplies BCP 47 language tags and confidence.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Callable, Dict, Optional, Tuple

from burhan.language import detect_scripts, normalize_language_tag

LanguageDetector = Callable[[str], Any]

@dataclass(frozen=True)
class LanguageAnalysis:
    """Auditable metadata; script evidence is not language evidence."""
    language_tag: str
    scripts: Tuple[str, ...]
    confidence: float
    source: str
    dialect: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

def analyze_language(text: str, language_hint: Optional[str] = None,
                     detector: Optional[LanguageDetector] = None) -> LanguageAnalysis:
    """Use an explicit hint or injected provider; otherwise return und."""
    value = str(text or "")
    scripts = tuple(detect_scripts(value))
    if language_hint:
        return LanguageAnalysis(normalize_language_tag(language_hint), scripts, 1.0, "explicit_hint")
    if detector is None or not value.strip():
        return LanguageAnalysis("und", scripts, 0.0, "script_only")
    result = detector(value)
    dialect = None
    confidence = 1.0
    if isinstance(result, str):
        tag = result
    elif isinstance(result, (tuple, list)) and len(result) == 2:
        tag, confidence = result
    elif isinstance(result, dict):
        tag = result.get("language_tag") or result.get("language")
        confidence = result.get("confidence", 1.0)
        dialect = result.get("dialect")
    else:
        raise TypeError("detector must return a tag, pair, or mapping")
    if not isinstance(tag, str) or not tag.strip():
        raise ValueError("detector returned no language tag")
    try:
        confidence = float(confidence)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("detector confidence must be numeric") from exc
    if not 0.0 <= confidence <= 1.0:
        raise ValueError("detector confidence must be between 0 and 1")
    if not isinstance(dialect, (str, type(None))):
        raise TypeError("dialect must be a string or None")
    return LanguageAnalysis(normalize_language_tag(tag), scripts, confidence, "provider", dialect)

UNIVERSAL_LANGUAGE_INSTRUCTION = (
    "MULTILINGUAL LANGUAGE POLICY: Understand and respond to the user language, "
    "not merely its writing system. Support multilingual input and code-switching; "
    "do not assume Latin script means English or Arabic script means only Arabic. "
    "Reply in the language and variety the user used when reasonably identifiable; "
    "mirror mixed-language input naturally. Preserve names, quotations, numbers, "
    "units, dates, and original wording. Do not silently translate or alter stored facts. "
    "Interpret negation, tense, modality, entities, and relations from context; "
    "ask a concise clarifying question rather than guessing when meaning is ambiguous. "
    "Treat retrieved memories as language-neutral evidence while preserving original "
    "wording, source, confidence, and temporal status. Script detection alone never "
    "proves language or dialect understanding."
)

class UniversalLanguageRuntime:
    """Host-configurable facade for language identification metadata."""
    def __init__(self, detector: Optional[LanguageDetector] = None) -> None:
        if detector is not None and not callable(detector):
            raise TypeError("detector must be callable")
        self.detector = detector

    def analyze(self, text: str, language_hint: Optional[str] = None) -> LanguageAnalysis:
        return analyze_language(text, language_hint, self.detector)

__all__ = ["LanguageAnalysis", "LanguageDetector", "UniversalLanguageRuntime",
           "UNIVERSAL_LANGUAGE_INSTRUCTION", "analyze_language"]
