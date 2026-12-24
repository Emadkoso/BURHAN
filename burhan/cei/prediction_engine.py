"""Pre-registered prediction evaluation and calibration; no automatic knowledge updates."""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional, Tuple


def _required_text(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(name + " must be a non-empty string")


def _utc_timestamp(name: str, value: str) -> datetime:
    _required_text(name, value)
    if not value.endswith("Z") or "T" not in value:
        raise ValueError(name + " must be a UTC timestamp ending in Z")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise ValueError(name + " must be a valid ISO-8601 timestamp") from exc
    if parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise ValueError(name + " must use UTC")
    return parsed


@dataclass(frozen=True)
class PredictionRegistration:
    prediction_id: str
    hypothesis_ref: str
    proposition: str
    predicted_event: str
    probability: float
    scope: str
    preregistered_at: str
    evaluation_deadline: str
    criteria: Tuple[str, ...] = ()
    evidence_refs: Tuple[str, ...] = ()

    def __post_init__(self):
        for name in ("prediction_id", "hypothesis_ref", "proposition", "predicted_event", "scope"):
            _required_text(name, getattr(self, name))
        if isinstance(self.probability, bool) or not isinstance(self.probability, (int, float)):
            raise TypeError("probability must be numeric")
        if not 0.0 <= self.probability <= 1.0:
            raise ValueError("probability must be between 0 and 1")
        registered = _utc_timestamp("preregistered_at", self.preregistered_at)
        deadline = _utc_timestamp("evaluation_deadline", self.evaluation_deadline)
        if deadline <= registered:
            raise ValueError("evaluation_deadline must follow preregistration")
        for name in ("criteria", "evidence_refs"):
            values = getattr(self, name)
            if not isinstance(values, tuple):
                raise TypeError(name + " must be a tuple")
            if any(not isinstance(v, str) or not v.strip() for v in values):
                raise ValueError(name + " must contain non-empty strings")
            if len(values) != len(set(values)):
                raise ValueError(name + " entries must be unique")


@dataclass(frozen=True)
class PredictionObservation:
    observation_id: str
    prediction_ref: str
    observed_event: bool
    observed_at: str
    evidence_refs: Tuple[str, ...]
    scope: str

    def __post_init__(self):
        for name in ("observation_id", "prediction_ref", "scope"):
            _required_text(name, getattr(self, name))
        if not isinstance(self.observed_event, bool):
            raise TypeError("observed_event must be bool")
        _utc_timestamp("observed_at", self.observed_at)
        if not isinstance(self.evidence_refs, tuple) or not self.evidence_refs:
            raise ValueError("observations require a non-empty evidence_refs tuple")
        if any(not isinstance(v, str) or not v.strip() for v in self.evidence_refs):
            raise ValueError("evidence_refs must contain non-empty strings")
        if len(self.evidence_refs) != len(set(self.evidence_refs)):
            raise ValueError("evidence_refs must be unique")


@dataclass(frozen=True)
class PredictionEvaluation:
    prediction_ref: str
    observation_ref: str
    outcome: str
    probability: float
    brier_score: float
    evaluated_at: str
    warning: str = (
        "Evaluation scores this registered prediction only; it does not prove "
        "the hypothesis, establish causality, or update knowledge automatically."
    )


def evaluate_prediction(registration: PredictionRegistration, observation: PredictionObservation) -> PredictionEvaluation:
    """Score one prediction after its registered event was observed."""
    if not isinstance(registration, PredictionRegistration):
        raise TypeError("registration must be PredictionRegistration")
    if not isinstance(observation, PredictionObservation):
        raise TypeError("observation must be PredictionObservation")
    if observation.prediction_ref != registration.prediction_id:
        raise ValueError("observation references a different prediction")
    if observation.scope != registration.scope:
        raise ValueError("observation scope does not match registered scope")
    observed_at = _utc_timestamp("observed_at", observation.observed_at)
    registered_at = _utc_timestamp("preregistered_at", registration.preregistered_at)
    deadline = _utc_timestamp("evaluation_deadline", registration.evaluation_deadline)
    if observed_at <= registered_at:
        raise ValueError("observation must occur after preregistration")
    if observed_at > deadline:
        raise ValueError("observation is after the registered evaluation deadline")
    score = (float(registration.probability) - float(observation.observed_event)) ** 2
    return PredictionEvaluation(
        prediction_ref=registration.prediction_id,
        observation_ref=observation.observation_id,
        outcome="CONFIRMED" if observation.observed_event else "NOT_OBSERVED",
        probability=float(registration.probability),
        brier_score=score,
        evaluated_at=observation.observed_at,
    )


@dataclass(frozen=True)
class CalibrationReport:
    sample_count: int
    mean_brier_score: Optional[float]
    observed_frequency: Optional[float]
    mean_forecast_probability: Optional[float]
    calibration_error: Optional[float]
    evaluation_refs: Tuple[str, ...]
    minimum_sample_notice: str = "Calibration summaries are descriptive; interpret small samples cautiously."


def build_calibration_report(evaluations: Tuple[PredictionEvaluation, ...], minimum_sample_size: int = 20) -> CalibrationReport:
    """Aggregate distinct scored predictions; never infer truth from a small sample."""
    if not isinstance(evaluations, tuple):
        raise TypeError("evaluations must be a tuple")
    if any(not isinstance(item, PredictionEvaluation) for item in evaluations):
        raise TypeError("evaluations must contain PredictionEvaluation values")
    if isinstance(minimum_sample_size, bool) or not isinstance(minimum_sample_size, int) or minimum_sample_size < 1:
        raise ValueError("minimum_sample_size must be a positive integer")
    refs = tuple(item.prediction_ref for item in evaluations)
    if len(refs) != len(set(refs)):
        raise ValueError("each prediction may be evaluated only once")
    count = len(evaluations)
    if count == 0:
        return CalibrationReport(0, None, None, None, None, ())
    mean_brier = sum(item.brier_score for item in evaluations) / count
    observed = sum(1 for item in evaluations if item.outcome == "CONFIRMED") / count
    forecast = sum(item.probability for item in evaluations) / count
    notice = (
        "Insufficient sample for a stable calibration claim; "
        + str(count) + " observed, " + str(minimum_sample_size) + " required."
        if count < minimum_sample_size else
        "Sample threshold met; report remains descriptive and scope-dependent."
    )
    return CalibrationReport(count, mean_brier, observed, forecast, abs(forecast - observed), refs, notice)
