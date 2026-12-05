import csv
import json
from pathlib import Path

import pytest

from src.evaluation.evaluate import align_predictions, evaluate_files
from src.evaluation.metrics import (
    ERROR_TYPES,
    binary_metrics,
    evaluate_method,
    matthews_corrcoef,
    normalize_error_tuple,
)


def _error(label="FK_TARGET_NOT_KEY", entity="orders", attribute="user_id", relationship="orders_users"):
    return {
        "error_type": label,
        "entity": entity,
        "attribute": attribute,
        "relationship": relationship,
    }


def _case(case_id, valid, errors=None):
    return {
        "case_id": case_id,
        "ground_truth": {"valid": valid, "errors": errors or []},
    }


def _prediction(case_id, method, valid, errors=None, runtime_ms=1.0):
    # Full prediction schema requires a message in each predicted error.
    predicted_errors = []
    for error in errors or []:
        predicted_errors.append({**error, "message": "test"})
    return {
        "case_id": case_id,
        "method": method,
        "predicted_valid": valid,
        "errors": predicted_errors,
        "runtime_ms": runtime_ms,
    }


def _write_jsonl(path: Path, rows):
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def test_binary_metrics_perfect_classifier():
    metrics = binary_metrics(tp=5, tn=5, fp=0, fn=0)
    assert metrics["accuracy"] == 1.0
    assert metrics["precision"] == 1.0
    assert metrics["recall"] == 1.0
    assert metrics["sensitivity"] == 1.0
    assert metrics["specificity"] == 1.0
    assert metrics["f1"] == 1.0
    assert metrics["mcc"] == 1.0
    assert metrics["false_positive_rate"] == 0.0


def test_mcc_known_value():
    # TP=3, TN=4, FP=1, FN=2 -> MCC = 10/sqrt(4*5*5*6)
    assert matthews_corrcoef(3, 4, 1, 2) == pytest.approx(10 / (600 ** 0.5))


def test_missing_and_null_locations_are_equivalent():
    a = {"error_type": "FK_TARGET_NOT_KEY", "entity": "orders"}
    b = {"error_type": "FK_TARGET_NOT_KEY", "entity": "orders", "attribute": None, "relationship": None}
    assert normalize_error_tuple(a) == normalize_error_tuple(b)


def test_evaluate_method_computes_binary_and_exact_metrics():
    err = _error()
    cases = [
        _case("A", True),
        _case("B", True),
        _case("C", False, [err]),
        _case("D", False, [err]),
    ]
    preds = [
        _prediction("A", "rule_based", True),       # TN
        _prediction("B", "rule_based", False, [err]), # FP
        _prediction("C", "rule_based", False, [err]), # TP, exact
        _prediction("D", "rule_based", True),       # FN
    ]

    overall, per_error = evaluate_method(cases, preds)
    assert overall["tp"] == 1
    assert overall["tn"] == 1
    assert overall["fp"] == 1
    assert overall["fn"] == 1
    assert overall["accuracy"] == 0.5
    assert overall["precision"] == 0.5
    assert overall["recall"] == 0.5
    assert overall["specificity"] == 0.5
    assert overall["f1"] == 0.5
    assert overall["mcc"] == 0.0
    assert overall["exact_type_set_accuracy"] == 0.5
    assert overall["exact_error_set_accuracy"] == 0.5
    assert overall["localization_accuracy"] == 0.5

    row = next(r for r in per_error if r["error_type"] == "FK_TARGET_NOT_KEY")
    assert row["support"] == 2
    assert row["tp"] == 1
    assert row["fp"] == 1
    assert row["fn"] == 1
    assert row["precision"] == 0.5
    assert row["recall"] == 0.5
    assert row["f1"] == 0.5


def test_macro_f1_includes_all_seven_error_types():
    err = _error()
    cases = [_case("A", False, [err])]
    preds = [_prediction("A", "rule_based", False, [err])]
    overall, per_error = evaluate_method(cases, preds)
    assert len(per_error) == len(ERROR_TYPES) == 7
    assert overall["macro_f1"] == pytest.approx(1 / 7)


def test_align_predictions_reorders_by_case_id():
    cases = [_case("A", True), _case("B", True)]
    preds = [_prediction("B", "rule_based", True), _prediction("A", "rule_based", True)]
    aligned = align_predictions(cases, preds, source="preds")
    assert [p["case_id"] for p in aligned] == ["A", "B"]


def test_align_predictions_rejects_missing_ids():
    cases = [_case("A", True), _case("B", True)]
    preds = [_prediction("A", "rule_based", True)]
    with pytest.raises(ValueError, match="missing 1 predictions"):
        align_predictions(cases, preds, source="preds")


def test_align_predictions_rejects_duplicate_ids():
    cases = [_case("A", True)]
    preds = [_prediction("A", "rule_based", True), _prediction("A", "rule_based", True)]
    with pytest.raises(ValueError, match="duplicate case_id"):
        align_predictions(cases, preds, source="preds")


def test_evaluate_files_writes_nonempty_csvs(tmp_path):
    err = _error()
    cases = [_case("A", True), _case("B", False, [err])]
    preds = [_prediction("A", "rule_based", True), _prediction("B", "rule_based", False, [err])]

    input_path = tmp_path / "test.jsonl"
    pred_path = tmp_path / "predictions.jsonl"
    output_dir = tmp_path / "results"
    _write_jsonl(input_path, cases)
    _write_jsonl(pred_path, preds)

    metrics_rows, per_error_rows = evaluate_files(
        input_path,
        [pred_path],
        output_dir=output_dir,
        make_figures=False,
    )

    assert len(metrics_rows) == 1
    assert len(per_error_rows) == 7
    assert (output_dir / "metrics.csv").stat().st_size > 0
    assert (output_dir / "per_error_metrics.csv").stat().st_size > 0

    with (output_dir / "metrics.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["method"] == "rule_based"
    assert float(rows[0]["accuracy"]) == 1.0


def test_evaluate_files_rejects_duplicate_method_files(tmp_path):
    cases = [_case("A", True)]
    pred = [_prediction("A", "rule_based", True)]
    input_path = tmp_path / "test.jsonl"
    pred1 = tmp_path / "p1.jsonl"
    pred2 = tmp_path / "p2.jsonl"
    _write_jsonl(input_path, cases)
    _write_jsonl(pred1, pred)
    _write_jsonl(pred2, pred)

    with pytest.raises(ValueError, match="multiple prediction files"):
        evaluate_files(input_path, [pred1, pred2], output_dir=tmp_path / "results", make_figures=False)
