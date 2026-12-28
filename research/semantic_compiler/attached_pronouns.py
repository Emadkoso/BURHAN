"""Controlled attached-pronoun candidates; not a general morphological parser."""
from dataclasses import dataclass
from .reference_resolution import resolve
from .reference_text import analyze
import re

# Explicit surface forms avoid stripping arbitrary final letters from names.
# Features describe the pronoun, not the host. "ه" can refer to a masculine
# singular; "ها" to a feminine singular; context may change interpretation.
FORMS = {
    "كتابه": ("كتاب", "m", "sg"), "كتابها": ("كتاب", "f", "sg"),
    "كتابهم": ("كتاب", "m", "pl"), "كتابهما": ("كتاب", "unknown", "du"),
    "منزله": ("منزل", "m", "sg"), "منزلها": ("منزل", "f", "sg"),
    "إنه": ("إن", "m", "sg"), "إنها": ("إن", "f", "sg"),
    "قرأه": ("قرأ", "m", "sg"), "قرأها": ("قرأ", "f", "sg"),
}
@dataclass(frozen=True)
class Attached:
    surface: str
    host: str
    position: int
    gender: str
    number: str
    result: object

def analyze_attached(text, scope="document"):
    """Return lexical candidates only; never certify syntactic resolution.
    Exact forms only. No claim of grammatical role or full coverage.
    """
    mentions, _ = analyze(text, scope)
    out = []
    for m in re.finditer(r"[\u0621-\u064a]+", text):
        form = FORMS.get(m.group())
        if form:
            host, gender, number = form
            result = resolve(mentions, scope, m.start(), gender, number, complete=False)
            out.append(Attached(m.group(), host, m.start(), gender, number, result))
    return tuple(out)
