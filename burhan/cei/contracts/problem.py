"""Problem contracts for BURHAN CEI. Python 3.9+, standard library only."""
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class ProblemSpec:
    task_id: str
    objective: str
    inputs: Tuple[str, ...] = ()
    constraints: Tuple[str, ...] = ()
    assumptions: Tuple[str, ...] = ()
    success_criteria: Tuple[str, ...] = ()
    allowed_actions: Tuple[str, ...] = ()
    risk_level: str = "low"
    deadline: Optional[str] = None

    def __post_init__(self):
        if not self.task_id.strip():
            raise ValueError("task_id must not be empty")
        if not self.objective.strip():
            raise ValueError("objective must not be empty")
        if self.risk_level not in ("low", "medium", "high", "critical"):
            raise ValueError("risk_level must be low, medium, high, or critical")
        for field_name in (
            "inputs", "constraints", "assumptions",
            "success_criteria", "allowed_actions",
        ):
            values = getattr(self, field_name)
            if not isinstance(values, tuple):
                raise TypeError(field_name + " must be a tuple")
            if any(not isinstance(value, str) or not value.strip() for value in values):
                raise ValueError(field_name + " entries must be non-empty strings")
