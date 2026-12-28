"""Controlled Arabic reference extraction; not a general Arabic parser."""
import re
from dataclasses import dataclass
from .reference_resolution import Mention, resolve

# Explicit lexical annotations, not gender guesses for arbitrary names.
NAMES = {"أحمد": "m", "خالد": "m", "محمد": "m", "علي": "m",
         "عمر": "m", "سارة": "f"}
PRONOUNS = {"هو": ("m", "sg"), "هي": ("f", "sg"),
            "هما": ("unknown", "du"), "هم": ("m", "pl"),
            "هن": ("f", "pl")}

@dataclass(frozen=True)
class Reference:
    token: str
    position: int
    result: object

def analyze(text, scope="document"):
    """Extract standalone tokens only. Never certify candidate completeness.

    This lexical pass does not parse syntax, attached pronouns, quotations,
    implicit subjects or cross-scope references. Names in quoted or negated
    text are still mentions, not assertions. Offsets refer to original text.
    """
    if not scope:
        raise ValueError("empty scope")
    mentions, references = [], []
    for match in re.finditer(r"[\u0621-\u064a]+", text):
        token = match.group()
        if token in NAMES:
            mentions.append(Mention("name@" + str(match.start()), scope,
                                    match.start(), NAMES[token], "sg"))
        elif token in PRONOUNS:
            gender, number = PRONOUNS[token]
            result = resolve(mentions, scope, match.start(), gender, number,
                             complete=False)
            references.append(Reference(token, match.start(), result))
    return tuple(mentions), tuple(references)
