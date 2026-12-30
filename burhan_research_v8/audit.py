"""Residual audit for fitted V8 models. Descriptive, not causal."""
from math import sqrt, isfinite

def audit(model, rows, target, names):
    """Report residual bias, MSE and input-residual correlations on one split."""
    if not rows or target in names or len(set(names)) != len(names):
        raise ValueError("nonempty rows and distinct input names required")
    errors = [float(r[target]) - model.predict(r) for r in rows]
    if not all(isfinite(e) for e in errors):
        raise ValueError("nonfinite residual")
    mean = sum(errors) / len(errors)
    centered = [e - mean for e in errors]
    energy = sum(e*e for e in centered)
    correlations = {}
    for name in names:
        values = [float(r[name]) for r in rows]
        if not all(isfinite(v) for v in values):
            raise ValueError("nonfinite input")
        avg = sum(values) / len(values)
        deviations = [v - avg for v in values]
        denom = sqrt(sum(v*v for v in deviations) * energy)
        correlations[name] = (sum(v*e for v,e in zip(deviations,centered))/denom
                              if denom > 1e-12 else None)
    return {"rows": len(rows), "bias": mean,
            "mse": sum(e*e for e in errors)/len(errors),
            "residual_correlations": correlations}
