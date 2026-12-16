"Statistical analysis: Paired Bootstrap (10,000 iters), 95% CI, Wilcoxon, Cohen's d, Holm-Bonferroni, Brier & ECE."

from __future__ import annotations

import math
from typing import Dict, List, Sequence, Tuple

import numpy as np

try:
    from scipy import stats as _scipy_stats
except ImportError:  # SciPy is optional; keep core benchmarks usable on constrained platforms.
    _scipy_stats = None


def bootstrap_ci_95(values: Sequence[float], n_boot: int = 10000, seed: int = 42) -> Tuple[float, float, float]:
    arr = np.asarray(values, dtype=float)
    if len(arr) == 0:
        return 0.0, 0.0, 0.0
    mean = float(np.mean(arr))
    if np.all(arr == arr[0]):
        return mean, mean, mean
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
    boot_means = np.mean(arr[idx], axis=1)
    lo, hi = np.percentile(boot_means, [2.5, 97.5])
    return mean, float(lo), float(hi)


def paired_bootstrap_p(a: Sequence[float], b: Sequence[float], n_boot: int = 10000, seed: int = 42) -> float:
    """Two-sided / directional paired bootstrap p-value with strict floor 1 / n_boot."""
    xa = np.asarray(a, dtype=float)
    xb = np.asarray(b, dtype=float)
    if len(xa) == 0 or len(xa) != len(xb):
        return 1.0
    diffs_obs = xa - xb
    if np.all(diffs_obs == 0):
        return 1.0
    rng = np.random.default_rng(seed)
    n = len(xa)
    obs_diff = float(np.mean(diffs_obs))
    idx = rng.integers(0, n, size=(n_boot, n))
    boot_diffs = np.mean(diffs_obs[idx], axis=1)
    if obs_diff >= 0:
        p = float(np.mean(boot_diffs <= 0))
    else:
        p = float(np.mean(boot_diffs >= 0))
    return max(p, 1.0 / float(n_boot))


def _wilcoxon_normal_approx(diff: np.ndarray) -> float:
    """Two-sided Wilcoxon signed-rank normal approximation with tie correction."""
    # Match SciPy's zero_method="zsplit": rank every absolute difference,
    # then split the rank mass of zero differences equally between both tails.
    n = int(len(diff))
    if n == 0:
        return 1.0

    abs_diff = np.abs(diff)
    order = np.argsort(abs_diff, kind="mergesort")
    sorted_abs = abs_diff[order]
    ranks = np.empty(n, dtype=float)
    tie_term = 0.0
    start = 0
    while start < n:
        end = start + 1
        while end < n and sorted_abs[end] == sorted_abs[start]:
            end += 1
        average_rank = (start + 1 + end) / 2.0
        ranks[order[start:end]] = average_rank
        tie_size = end - start
        if tie_size > 1:
            tie_term += tie_size ** 3 - tie_size
        start = end

    positive_rank_sum = float(
        np.sum(ranks[diff > 0]) + 0.5 * np.sum(ranks[diff == 0])
    )
    mean = n * (n + 1) / 4.0
    variance = (n * (n + 1) * (2 * n + 1) - tie_term / 2.0) / 24.0
    if variance <= 0:
        return 1.0
    # Continuity correction for the discrete signed-rank statistic.
    delta = max(0.0, abs(positive_rank_sum - mean) - 0.5)
    z = delta / math.sqrt(variance)
    return min(1.0, max(0.0, math.erfc(z / math.sqrt(2.0))))


def wilcoxon_test(a: Sequence[float], b: Sequence[float]) -> float:
    """Two-sided paired Wilcoxon test; uses SciPy when present, otherwise a tie-corrected normal approximation."""
    xa = np.asarray(a, dtype=float)
    xb = np.asarray(b, dtype=float)
    if len(xa) == 0 or len(xa) != len(xb):
        return 1.0
    diff = xa - xb
    if np.all(diff == 0):
        return 1.0
    if _scipy_stats is not None:
        try:
            _, p = _scipy_stats.wilcoxon(xa, xb, zero_method="zsplit", alternative="two-sided")
            return float(p) if not math.isnan(p) else 1.0
        except Exception:
            pass
    return _wilcoxon_normal_approx(diff)


def cohens_d(a: Sequence[float], b: Sequence[float]) -> float:
    xa = np.asarray(a, dtype=float)
    xb = np.asarray(b, dtype=float)
    if len(xa) < 2 or len(xb) < 2:
        return 0.0
    diff_mean = float(np.mean(xa) - np.mean(xb))
    va = float(np.var(xa, ddof=1))
    vb = float(np.var(xb, ddof=1))
    if va == 0.0 and vb == 0.0:
        if diff_mean == 0.0:
            return 0.0
        return float("inf") if diff_mean > 0 else float("-inf")
    pooled_std = math.sqrt((va + vb) / 2.0)
    if pooled_std == 0.0:
        return float("inf") if diff_mean > 0 else float("-inf")
    return float(diff_mean / pooled_std)


def brier_score(confidences: Sequence[float], outcomes: Sequence[bool | float]) -> float:
    """Brier score = mean((confidence - outcome)^2).
    Note: Low Brier with constant confidence=1.0 and outcome=True can mask uncalibrated overconfidence;
    always pair with ECE and a reliability curve.
    """
    if len(confidences) == 0:
        return 0.0
    c = np.asarray(confidences, dtype=float)
    y = np.asarray(outcomes, dtype=float)
    return float(np.mean((c - y) ** 2))


def expected_calibration_error(
    confidences: Sequence[float],
    outcomes: Sequence[bool | float],
    n_bins: int = 10,
) -> Tuple[float, List[Tuple[float, float, int]]]:
    """Compute ECE and per-bin (mean_conf, mean_acc, count) across n_bins."""
    if len(confidences) == 0:
        return 0.0, []
    c = np.clip(np.asarray(confidences, dtype=float), 0.0, 1.0)
    y = np.asarray(outcomes, dtype=float)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    bin_stats: List[Tuple[float, float, int]] = []
    n = len(c)
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        if i == n_bins - 1:
            mask = (c >= lo) & (c <= hi)
        else:
            mask = (c >= lo) & (c < hi)
        cnt = int(np.sum(mask))
        if cnt > 0:
            mc = float(np.mean(c[mask]))
            ma = float(np.mean(y[mask]))
            ece += (cnt / n) * abs(mc - ma)
            bin_stats.append((mc, ma, cnt))
    return float(ece), bin_stats


def holm_bonferroni(p_values: Dict[str, float]) -> Dict[str, float]:
    items = sorted(p_values.items(), key=lambda kv: kv[1])
    m = len(items)
    adjusted: Dict[str, float] = {}
    prev = 0.0
    for rank, (k, p) in enumerate(items):
        adj = min(1.0, max(prev, p * (m - rank)))
        adjusted[k] = adj
        prev = adj
    return adjusted
