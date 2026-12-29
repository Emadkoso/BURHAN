"""Bounded exception syntax, not a general Arabic exception interpreter."""
from dataclasses import dataclass
import re
from .semantic import normalize, parse

@dataclass(frozen=True)
class ExceptionScope:
    base: object
    exception: object
    surface: str


def extract(text):
    """Recognize فقط: <comparison>، إلا إذا <comparison>.
    The base is defeasible, never an unconditional fact.
    """
    if any(c in text for c in "?؟!؛."):
        return None
    m = re.fullmatch(r"(.+?)،\s*إلا إذا (.+)", normalize(text))
    if not m:
        return None
    a, b = map(parse, m.groups())
    if not a or not b:
        return None
    if any(c.attribution or c.modality != "asserted" for c in (a, b)):
        return None
    return ExceptionScope(a, b, text)
