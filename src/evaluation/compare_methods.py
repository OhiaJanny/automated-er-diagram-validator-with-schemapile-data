"""Summarize and rank method-level results produced by evaluate.py."""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path
from typing import Any, Sequence


HIGHER_IS_BETTER = (
    "accuracy",
    "precision",
    "recall",
    "specificity",
    "f1",
    "balanced_accuracy",
    "mcc",
    "macro_f1",
    "exact_type_set_accuracy",
    "exact_error_set_accuracy",
    "localization_accuracy",
)

LOWER_IS_BETTER = (
    "false_positive_rate",
    "runtime_mean_ms",
    "runtime_median_ms",
    "runtime_p95_ms",
    "runtime_max_ms",
)

TIE_REL_TOL = 1e-12
TIE_ABS_TOL = 1e-12


def load_csv(path: str | Path) -> list[dict[str, str]]:
    """Load a CSV file into a list of dictionaries."""
    with Path(path).open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _as_float(row: dict[str, str], key: str) -> float | None:
    """Convert a CSV value to float, preserving missing values as None."""
    value = row.get(key, "")
    if value in ("", None):
        return None
    return float(value)


def _values_equal(a: float, b: float) -> bool:
    """Return True when two metric values should be treated as tied."""
    return math.isclose(
        a,
        b,
        rel_tol=TIE_REL_TOL,
        abs_tol=TIE_ABS_TOL,
    )


def _rank_metric(
    rows: Sequence[dict[str, str]],
    metric: str,
    *,
    higher_is_better: bool,
) -> list[dict[str, Any]]:
    """
    Rank methods for one metric using dense ranking.

    Examples:
        values 1.0, 1.0, 0.8 -> ranks 1, 1, 2
        values 0.1, 0.1, 0.5 -> ranks 1, 1, 2
        when lower values are better.
    """
    available: list[tuple[dict[str, str], float]] = []
    missing: list[dict[str, str]] = []

    for row in rows:
        value = _as_float(row, metric)
        if value is None:
            missing.append(row)
        else:
            available.append((row, value))

    available.sort(
        key=lambda item: item[1],
        reverse=higher_is_better,
    )

    ranked: list[dict[str, Any]] = []
    previous_value: float | None = None
    dense_rank = 0

    for row, value in available:
        if previous_value is None or not _values_equal(value, previous_value):
            dense_rank += 1
            previous_value = value

        ranked.append(
            {
                "metric": metric,
                "rank": dense_rank,
                "method": row["method"],
                "value": value,
            }
        )

    # Preserve methods with unavailable metrics without treating missing
    # values as either zero or a valid best/worst score.
    for row in missing:
        ranked.append(
            {
                "metric": metric,
                "rank": "",
                "method": row["method"],
                "value": "",
            }
        )

    return ranked


def build_rankings(
    rows: Sequence[dict[str, str]],
) -> list[dict[str, Any]]:
    """Build dense rankings for all supported evaluation metrics."""
    rankings: list[dict[str, Any]] = []

    for metric in HIGHER_IS_BETTER:
        rankings.extend(
            _rank_metric(
                rows,
                metric,
                higher_is_better=True,
            )
        )

    for metric in LOWER_IS_BETTER:
        rankings.extend(
            _rank_metric(
                rows,
                metric,
                higher_is_better=False,
            )
        )

    return rankings


def write_csv(
    path: Path,
    rows: Sequence[dict[str, Any]],
) -> None:
    """Write method rankings to CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "metric",
                "rank",
                "method",
                "value",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)


def _format_best_methods(
    rankings: Sequence[dict[str, Any]],
    metric: str,
) -> str:
    """Format all first-ranked methods for a metric."""
    winners = [
        row
        for row in rankings
        if row["metric"] == metric
        and row["rank"] == 1
    ]

    if not winners:
        return "no available result"

    methods = ", ".join(
        row["method"]
        for row in winners
    )

    value = float(winners[0]["value"])
    direction = (
        "lowest"
        if metric in LOWER_IS_BETTER
        else "highest"
    )

    if len(winners) > 1:
        return (
            f"{methods} "
            f"(tie; {direction} = {value:.4f})"
        )

    return (
        f"{methods} "
        f"({direction} = {value:.4f})"
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Rank ER-validation methods from "
            "results/metrics.csv"
        )
    )

    parser.add_argument(
        "--metrics",
        default="results/metrics.csv",
        help="Path to the method-level metrics CSV.",
    )

    parser.add_argument(
        "--output",
        default="results/method_rankings.csv",
        help="Path for the generated ranking CSV.",
    )

    args = parser.parse_args(argv)

    rows = load_csv(args.metrics)

    if not rows:
        raise ValueError(
            f"{args.metrics} contains no method rows"
        )

    if any("method" not in row for row in rows):
        raise ValueError(
            f"{args.metrics} is missing the 'method' column"
        )

    rankings = build_rankings(rows)

    write_csv(
        Path(args.output),
        rankings,
    )

    print("Method comparison")
    print("=================")

    summary_metrics = (
        "accuracy",
        "f1",
        "macro_f1",
        "mcc",
        "localization_accuracy",
        "runtime_mean_ms",
    )

    for metric in summary_metrics:
        print(
            f"{metric}: "
            f"{_format_best_methods(rankings, metric)}"
        )

    print(f"Wrote {args.output}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())