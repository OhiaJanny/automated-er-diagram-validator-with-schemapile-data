"""Shared evaluation metrics for ER-diagram validators.

The benchmark treats *invalid* as the positive class for binary validity metrics.
Per-error metrics are multi-label, one-vs-rest over the seven official error types.
"""

from __future__ import annotations

from collections import Counter
from math import sqrt
from statistics import mean, median
from typing import Any, Iterable, Mapping, Sequence

from src.core.constants import ERROR_TYPES as SHARED_ERROR_TYPES

ERROR_TYPES: tuple[str, ...] = tuple(SHARED_ERROR_TYPES)

LOCATION_FIELDS = ("error_type", "entity", "attribute", "relationship")


def safe_div(numerator: float, denominator: float) -> float:
    """Return numerator/denominator, or 0 when denominator is zero."""
    return numerator / denominator if denominator else 0.0


def f1_score(precision: float, recall: float) -> float:
    return safe_div(2.0 * precision * recall, precision + recall)


def matthews_corrcoef(tp: int, tn: int, fp: int, fn: int) -> float:
    """Binary Matthews correlation coefficient with a safe zero denominator."""
    denominator = sqrt((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn))
    return safe_div(tp * tn - fp * fn, denominator)


def binary_confusion(gold_invalid: Sequence[bool], pred_invalid: Sequence[bool]) -> dict[str, int]:
    if len(gold_invalid) != len(pred_invalid):
        raise ValueError("gold_invalid and pred_invalid must have the same length")

    tp = tn = fp = fn = 0
    for gold, pred in zip(gold_invalid, pred_invalid):
        if gold and pred:
            tp += 1
        elif not gold and not pred:
            tn += 1
        elif not gold and pred:
            fp += 1
        else:
            fn += 1
    return {"tp": tp, "tn": tn, "fp": fp, "fn": fn}


def binary_metrics(tp: int, tn: int, fp: int, fn: int) -> dict[str, float]:
    """Binary metrics with INVALID as the positive class."""
    total = tp + tn + fp + fn
    precision = safe_div(tp, tp + fp)
    recall = safe_div(tp, tp + fn)
    specificity = safe_div(tn, tn + fp)
    f1 = f1_score(precision, recall)
    accuracy = safe_div(tp + tn, total)
    fpr = safe_div(fp, fp + tn)
    balanced_accuracy = (recall + specificity) / 2.0
    mcc = matthews_corrcoef(tp, tn, fp, fn)

    return {
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "sensitivity": recall,
        "specificity": specificity,
        "f1": f1,
        "balanced_accuracy": balanced_accuracy,
        "mcc": mcc,
        "false_positive_rate": fpr,
    }


def normalize_error_tuple(error: Mapping[str, Any]) -> tuple[Any, Any, Any, Any]:
    """Normalize one error for exact matching.

    Missing location fields and explicit null values are intentionally equivalent.
    The human-readable message is not part of correctness evaluation.
    """
    return tuple(error.get(field) for field in LOCATION_FIELDS)  # type: ignore[return-value]


def error_type_set(errors: Iterable[Mapping[str, Any]]) -> set[str]:
    return {
        str(error.get("error_type"))
        for error in errors
        if error.get("error_type") is not None
    }


def exact_error_counter(errors: Iterable[Mapping[str, Any]]) -> Counter[tuple[Any, Any, Any, Any]]:
    return Counter(normalize_error_tuple(error) for error in errors)


def percentile(values: Sequence[float], q: float) -> float:
    """Linear-interpolated percentile for q in [0, 1]."""
    if not values:
        return 0.0
    if not 0.0 <= q <= 1.0:
        raise ValueError("q must be between 0 and 1")
    ordered = sorted(float(v) for v in values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * q
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def runtime_metrics(runtime_ms: Sequence[float]) -> dict[str, float]:
    values = [float(v) for v in runtime_ms]
    if not values:
        return {
            "runtime_mean_ms": 0.0,
            "runtime_median_ms": 0.0,
            "runtime_p95_ms": 0.0,
            "runtime_max_ms": 0.0,
        }
    return {
        "runtime_mean_ms": mean(values),
        "runtime_median_ms": median(values),
        "runtime_p95_ms": percentile(values, 0.95),
        "runtime_max_ms": max(values),
    }


def evaluate_method(
    cases: Sequence[Mapping[str, Any]],
    predictions: Sequence[Mapping[str, Any]],
    *,
    error_types: Sequence[str] = ERROR_TYPES,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Evaluate one method after case IDs have been aligned.

    Returns (overall_metrics, per_error_rows).
    """
    if len(cases) != len(predictions):
        raise ValueError("cases and predictions must have the same length")
    if not cases:
        raise ValueError("cannot evaluate an empty case set")

    methods = {str(pred.get("method")) for pred in predictions}
    if len(methods) != 1:
        raise ValueError(f"prediction file must contain exactly one method; found {sorted(methods)}")
    method = next(iter(methods))

    gold_invalid: list[bool] = []
    pred_invalid: list[bool] = []
    runtimes: list[float] = []
    exact_type_matches = 0
    exact_error_matches = 0
    localization_matched = 0
    localization_total = 0

    per_error_counts: dict[str, dict[str, int]] = {
        label: {"tp": 0, "fp": 0, "fn": 0, "tn": 0, "support": 0, "predicted_positive": 0}
        for label in error_types
    }

    for case, pred in zip(cases, predictions):
        gt = case.get("ground_truth")
        if not isinstance(gt, Mapping) or "valid" not in gt:
            raise ValueError(f"case {case.get('case_id')} is missing ground_truth.valid")

        gold_errors = gt.get("errors") or []
        predicted_errors = pred.get("errors") or []
        if not isinstance(gold_errors, list) or not isinstance(predicted_errors, list):
            raise ValueError("ground-truth and predicted errors must be lists")

        gold_is_invalid = not bool(gt["valid"])
        pred_is_invalid = not bool(pred.get("predicted_valid"))
        gold_invalid.append(gold_is_invalid)
        pred_invalid.append(pred_is_invalid)

        runtime = float(pred.get("runtime_ms", 0.0))
        if runtime < 0:
            raise ValueError(f"negative runtime for case {case.get('case_id')}")
        runtimes.append(runtime)

        gold_types = error_type_set(gold_errors)
        predicted_types = error_type_set(predicted_errors)
        if gold_types == predicted_types:
            exact_type_matches += 1

        gold_counter = exact_error_counter(gold_errors)
        pred_counter = exact_error_counter(predicted_errors)
        if gold_counter == pred_counter:
            exact_error_matches += 1

        localization_matched += sum((gold_counter & pred_counter).values())
        localization_total += sum(gold_counter.values())

        for label in error_types:
            gold_has = label in gold_types
            pred_has = label in predicted_types
            counts = per_error_counts[label]
            if gold_has:
                counts["support"] += 1
            if pred_has:
                counts["predicted_positive"] += 1
            if gold_has and pred_has:
                counts["tp"] += 1
            elif not gold_has and pred_has:
                counts["fp"] += 1
            elif gold_has and not pred_has:
                counts["fn"] += 1
            else:
                counts["tn"] += 1

    confusion = binary_confusion(gold_invalid, pred_invalid)
    overall: dict[str, Any] = {
        "method": method,
        "n_cases": len(cases),
        "n_gold_valid": sum(not x for x in gold_invalid),
        "n_gold_invalid": sum(gold_invalid),
        "n_predicted_valid": sum(not x for x in pred_invalid),
        "n_predicted_invalid": sum(pred_invalid),
        **confusion,
        **binary_metrics(**confusion),
        "exact_type_set_accuracy": safe_div(exact_type_matches, len(cases)),
        "exact_error_set_accuracy": safe_div(exact_error_matches, len(cases)),
        "localization_accuracy": safe_div(localization_matched, localization_total),
        "localization_matched": localization_matched,
        "localization_total": localization_total,
        **runtime_metrics(runtimes),
    }

    per_error_rows: list[dict[str, Any]] = []
    for label in error_types:
        counts = per_error_counts[label]
        precision = safe_div(counts["tp"], counts["tp"] + counts["fp"])
        recall = safe_div(counts["tp"], counts["tp"] + counts["fn"])
        specificity = safe_div(counts["tn"], counts["tn"] + counts["fp"])
        row = {
            "method": method,
            "error_type": label,
            **counts,
            "precision": precision,
            "recall": recall,
            "sensitivity": recall,
            "specificity": specificity,
            "f1": f1_score(precision, recall),
        }
        per_error_rows.append(row)

    overall["macro_precision"] = mean(row["precision"] for row in per_error_rows)
    overall["macro_recall"] = mean(row["recall"] for row in per_error_rows)
    overall["macro_f1"] = mean(row["f1"] for row in per_error_rows)

    return overall, per_error_rows
