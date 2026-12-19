"""External benchmark on the classic Tennessee Eastman Process (TEP) data.

The dataset is a simulated chemical-plant process, not measured plant telemetry.
The graph is estimated only from normal training data using lag-one absolute
correlation; it is an association graph, not a causal/physical topology.
No test labels or test samples are used to fit scaling, graph, or thresholds.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import rankdata

from burhan.cim_monitor import CIMPropagationMonitor

DATASET_REVISION = "ebf3e431712f0e213152bb24ffd952234a2b9212"
DATASET_BASE_URL = (
    "https://huggingface.co/spaces/jkitchin/tennessee-eastman-process/"
    f"resolve/{DATASET_REVISION}/data"
)
N_FEATURES = 52
FAULT_ONSET = 160
FIT_END = 320
CALIBRATION_QUANTILE = 0.99
TOP_K_PARENTS = 3
NODE_NAMES = [f"tep_var_{i + 1:02d}" for i in range(N_FEATURES)]

# Both previously documented candidates are evaluated independently.
# Neither is selected or tuned using TEP test outcomes.
CONFIGS = {
    "skab_v2_reported": {
        "alpha": 0.70, "beta": 0.25, "gamma": 1.00, "tau": 0.35,
    },
    "hai_protocol_candidate": {
        "alpha": 0.70, "beta": 0.25, "gamma": 0.50, "tau": 0.00,
    },
}


def load_series(path: Path) -> np.ndarray:
    data = np.loadtxt(path, dtype=np.float64)
    if data.ndim != 2:
        raise ValueError(f"{path.name}: expected a 2-D matrix, got {data.shape}")
    # The pinned Fortran reference files are stored as variables x samples.
    # Convert to the benchmark convention samples x variables.
    if data.shape[0] == N_FEATURES and data.shape[1] > N_FEATURES:
        data = data.T
    if data.shape[1] != N_FEATURES:
        raise ValueError(f"{path.name}: expected {N_FEATURES} variables, got {data.shape}")
    if not np.isfinite(data).all():
        raise ValueError(f"{path.name}: non-finite values found")
    return data


def estimate_normalizer_and_graph(normal_train: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    if normal_train.ndim != 2 or normal_train.shape[1] != N_FEATURES or normal_train.shape[0] <= FIT_END:
        raise ValueError("normal training data must contain more than 320 rows and exactly 52 columns")
    fit = normal_train[:FIT_END]
    mean = fit.mean(axis=0)
    scale = fit.std(axis=0, ddof=1)
    scale[scale < 1e-10] = 1.0
    z = (fit - mean) / scale

    # W[target, source] encodes source(t-1) -> target(t), estimated from
    # normal-only training data. Absolute correlation gives nonnegative weights.
    weights = np.zeros((N_FEATURES, N_FEATURES), dtype=np.float64)
    previous, current = z[:-1], z[1:]
    for target in range(N_FEATURES):
        ranked: list[tuple[float, int]] = []
        for source in range(N_FEATURES):
            if source == target:
                continue
            a, b = previous[:, source], current[:, target]
            if np.std(a) < 1e-12 or np.std(b) < 1e-12:
                score = 0.0
            else:
                score = float(abs(np.corrcoef(a, b)[0, 1]))
                if not np.isfinite(score):
                    score = 0.0
            ranked.append((score, source))
        ranked.sort(reverse=True)
        for score, source in ranked[:TOP_K_PARENTS]:
            if score > 0.0:
                weights[target, source] = score
    if not np.any(weights):
        raise ValueError("normal-only lagged correlation graph is empty")
    return mean, scale, weights


def _cim_scores(z: np.ndarray, weights: np.ndarray, config: dict[str, float]) -> np.ndarray:
    monitor = CIMPropagationMonitor(
        NODE_NAMES, weights,
        alpha=config["alpha"], beta=config["beta"],
        gamma=config["gamma"], tau=config["tau"],
        local_threshold=3.0, signal_threshold=0.10,
    )
    scores = np.empty(z.shape[0], dtype=np.float64)
    for t, row in enumerate(z):
        result = monitor.observe(dict(zip(NODE_NAMES, row.tolist())))
        scores[t] = float(result["score_l2"])
    return scores


def average_precision(labels: np.ndarray, scores: np.ndarray) -> float:
    labels = np.asarray(labels, dtype=np.int8)
    scores = np.asarray(scores, dtype=np.float64)
    positives = int(labels.sum())
    if positives == 0:
        return float("nan")
    order = np.argsort(-scores, kind="mergesort")
    y, sorted_scores = labels[order], scores[order]
    tp = fp = 0
    previous_recall = 0.0
    ap = 0.0
    index = 0
    while index < len(y):
        end = index + 1
        while end < len(y) and sorted_scores[end] == sorted_scores[index]:
            end += 1
        group = y[index:end]
        tp += int(group.sum())
        fp += int(len(group) - group.sum())
        recall = tp / positives
        precision = tp / (tp + fp)
        ap += (recall - previous_recall) * precision
        previous_recall = recall
        index = end
    return float(ap)


def roc_auc(labels: np.ndarray, scores: np.ndarray) -> float:
    labels = np.asarray(labels, dtype=np.int8)
    positives = int(labels.sum())
    negatives = len(labels) - positives
    if positives == 0 or negatives == 0:
        return float("nan")
    ranks = rankdata(np.asarray(scores, dtype=np.float64))
    return float((ranks[labels == 1].sum() - positives * (positives + 1) / 2)
                 / (positives * negatives))


def episode_metrics(scores: np.ndarray, threshold: float) -> dict[str, Any]:
    if len(scores) <= FAULT_ONSET:
        raise ValueError("test trajectory is too short to contain the declared fault onset")
    labels = np.zeros(len(scores), dtype=np.int8)
    labels[FAULT_ONSET:] = 1
    predicted = scores >= threshold
    tp = int(np.sum(predicted & (labels == 1)))
    fp = int(np.sum(predicted & (labels == 0)))
    fn = int(np.sum((~predicted) & (labels == 1)))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    flagged = np.flatnonzero(predicted[FAULT_ONSET:])
    delay = int(flagged[0]) if len(flagged) else None
    return {
        "average_precision": average_precision(labels, scores),
        "roc_auc": roc_auc(labels, scores),
        "f1_at_frozen_threshold": f1,
        "pre_onset_false_alarm_rate": float(predicted[:FAULT_ONSET].mean()),
        "post_onset_recall": float(predicted[FAULT_ONSET:].mean()),
        "first_alarm_delay_samples": delay,
        "first_alarm_delay_minutes": None if delay is None else delay * 3,
    }


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_benchmark(data_dir: Path) -> dict[str, Any]:
    normal_train_path = data_dir / "d00.dat"
    normal_test_path = data_dir / "d00_te.dat"
    normal_train = load_series(normal_train_path)
    normal_test = load_series(normal_test_path)
    if len(normal_train) != 500 or len(normal_test) != 960:
        raise ValueError("pinned TEP reference files must contain 500 normal-training and 960 normal-testing samples")
    mean, scale, weights = estimate_normalizer_and_graph(normal_train)
    calibration_z = (normal_train[FIT_END:] - mean) / scale
    normal_test_z = (normal_test - mean) / scale

    per_config: dict[str, Any] = {}
    for config_name, config in CONFIGS.items():
        raw_calibration = np.linalg.norm(calibration_z, axis=1)
        cim_calibration = _cim_scores(calibration_z, weights, config)
        raw_threshold = float(np.quantile(raw_calibration, CALIBRATION_QUANTILE))
        cim_threshold = float(np.quantile(cim_calibration, CALIBRATION_QUANTILE))
        raw_normal_scores = np.linalg.norm(normal_test_z, axis=1)
        cim_normal_scores = _cim_scores(normal_test_z, weights, config)
        raw_normal_far = float(np.mean(raw_normal_scores >= raw_threshold))
        cim_normal_far = float(np.mean(cim_normal_scores >= cim_threshold))

        raw_rows: dict[str, Any] = {}
        cim_rows: dict[str, Any] = {}
        for fault_id in range(1, 22):
            series = load_series(data_dir / f"d{fault_id:02d}_te.dat")
            if len(series) != 960:
                raise ValueError(f"fault {fault_id:02d} test file must contain 960 samples")
            z = (series - mean) / scale
            raw_scores = np.linalg.norm(z, axis=1)
            cim_scores = _cim_scores(z, weights, config)
            raw_rows[str(fault_id)] = episode_metrics(raw_scores, raw_threshold)
            cim_rows[str(fault_id)] = episode_metrics(cim_scores, cim_threshold)

        def macro(rows: dict[str, Any], key: str) -> float:
            values = [float(row[key]) for row in rows.values() if np.isfinite(row[key])]
            return float(np.mean(values)) if values else float("nan")

        per_config[config_name] = {
            "parameters": config,
            "threshold_calibration": {
                "source": "normal training samples 321-480 only",
                "quantile": CALIBRATION_QUANTILE,
                "raw_norm_threshold": raw_threshold,
                "cim_state_l2_threshold": cim_threshold,
            },
            "normal_test_false_alarm_rate": {
                "raw_norm": raw_normal_far,
                "cim_state_l2": cim_normal_far,
            },
            "macro_over_21_fault_types": {
                "average_precision": {
                    "raw_norm": macro(raw_rows, "average_precision"),
                    "cim_state_l2": macro(cim_rows, "average_precision"),
                },
                "roc_auc": {
                    "raw_norm": macro(raw_rows, "roc_auc"),
                    "cim_state_l2": macro(cim_rows, "roc_auc"),
                },
                "f1": {
                    "raw_norm": macro(raw_rows, "f1_at_frozen_threshold"),
                    "cim_state_l2": macro(cim_rows, "f1_at_frozen_threshold"),
                },
                "pre_onset_false_alarm_rate": {
                    "raw_norm": macro(raw_rows, "pre_onset_false_alarm_rate"),
                    "cim_state_l2": macro(cim_rows, "pre_onset_false_alarm_rate"),
                },
                "post_onset_recall": {
                    "raw_norm": macro(raw_rows, "post_onset_recall"),
                    "cim_state_l2": macro(cim_rows, "post_onset_recall"),
                },
            },
            "per_fault": {"raw_norm": raw_rows, "cim_state_l2": cim_rows},
        }

    files = [normal_train_path, normal_test_path] + [
        data_dir / f"d{fault_id:02d}_te.dat" for fault_id in range(1, 22)
    ]
    return {
        "benchmark": "cim_tep_external_validation_v1",
        "dataset": "Tennessee Eastman Process classic reference trajectories",
        "dataset_type": "simulated chemical-plant process; not real plant telemetry",
        "dataset_source": DATASET_BASE_URL,
        "dataset_revision": DATASET_REVISION,
        "dataset_readme": (
            "https://huggingface.co/spaces/jkitchin/tennessee-eastman-process/"
            f"blob/{DATASET_REVISION}/data/README.md"
        ),
        "protocol": {
            "features": N_FEATURES,
            "normal_train_samples": int(len(normal_train)),
            "normal_test_samples": int(len(normal_test)),
            "fault_types": list(range(1, 22)),
            "samples_per_fault": 960,
            "fault_onset_sample": FAULT_ONSET,
            "fault_onset_basis": "8 hours at 3-minute sampling interval",
            "fit_samples": f"normal training samples 1-{FIT_END}",
            "calibration_samples": f"normal training samples {FIT_END + 1}-{len(normal_train)}",
            "raw_training_file_shape_note": "Pinned mirror README describes 480 training samples, but inspected d00.dat stores 500 samples across 52 variable rows; loader transposes it to 500 x 52.",
            "calibration_quantile": CALIBRATION_QUANTILE,
            "graph": (
                f"top-{TOP_K_PARENTS} absolute lag-one correlations per target, "
                "estimated on normal training samples only; association graph, not causal"
            ),
            "test_tuning": "none; graph, scaling, thresholds and parameters fixed without test labels",
            "comparison": "raw standardized deviation L2 norm versus CIM recurrent-state L2 norm",
        },
        "graph": {
            "directed_edges": int(np.count_nonzero(weights)),
            "nonzero_weight_min": float(weights[weights > 0].min()),
            "nonzero_weight_max": float(weights.max()),
        },
        "configurations": per_config,
        "data_file_sha256": {path.name: _sha256(path) for path in files},
        "limitations": [
            "classic TEP trajectories are simulated, not measurements from an operating industrial plant",
            "one test trajectory per fault type; no independent replicate seeds in this reference bundle",
            "lagged correlation graph is observational association, not a verified physical or causal graph",
            "results are descriptive external-benchmark evidence, not statistical proof of generalization",
            "CIM scores are compared with a raw-deviation baseline, not a comprehensive SOTA model suite",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run_benchmark(args.data_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "benchmark": report["benchmark"],
        "fault_types": report["protocol"]["fault_types"],
        "configurations": {
            name: item["macro_over_21_fault_types"]
            for name, item in report["configurations"].items()
        },
        "report": str(args.output),
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
