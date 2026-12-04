"""
Score the rule-based validator against ground truth on every split and
under ablated settings. The numbers in this method's README come from
this script.

Run from the repository root:

    python -m src.methods.rule_based.analyze_results

Reads data/{train,dev,test}.jsonl and runs the validator directly, so
no prediction file is needed. Each case is stripped of its ground truth
before it reaches the validator.

This is a method-local analysis script, not the shared evaluation code
in src/evaluation/.
"""

from __future__ import annotations

import collections
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from src.core.constants import ERROR_TYPES
from src.core.io import load_jsonl, prepare_case_for_method
from src.methods.rule_based.validator import RuleBasedValidator, RuleConfig

ROOT = Path(__file__).resolve().parents[3]
SPLITS = ("train", "dev", "test")

DEFAULT = RuleConfig()

# (label, configuration) pairs of the settings ablation.
SETTINGS: list[tuple[str, RuleConfig]] = [
    ("Default", DEFAULT),
    ("suppress_cascades = false", replace(DEFAULT, suppress_cascades=False)),
    (
        "single_column_pk_implies_unique = true",
        replace(DEFAULT, single_column_pk_implies_unique=True),
    ),
    ("treat_unique_as_key = false", replace(DEFAULT, treat_unique_as_key=False)),
    ("use_requirements = false", replace(DEFAULT, use_requirements=False)),
    (
        "report_unsupported_relationship = false",
        replace(DEFAULT, report_unsupported_relationship=False),
    ),
    ("name_tiebreak = false", replace(DEFAULT, name_tiebreak=False)),
    (
        "synthesize_missing_relationship_name = true",
        replace(DEFAULT, synthesize_missing_relationship_name=True),
    ),
]


@dataclass
class Score:
    cases: int = 0
    validity: int = 0
    exact: int = 0
    located: int = 0
    false_positives: int = 0
    false_negatives: int = 0
    runtime_ms: list[float] = field(default_factory=list)
    per_type: dict[str, collections.Counter] = field(
        default_factory=lambda: collections.defaultdict(collections.Counter)
    )

    def add(self, other: "Score") -> None:
        self.cases += other.cases
        self.validity += other.validity
        self.exact += other.exact
        self.located += other.located
        self.false_positives += other.false_positives
        self.false_negatives += other.false_negatives
        self.runtime_ms += other.runtime_ms

        for label, counts in other.per_type.items():
            self.per_type[label].update(counts)


def location(error: Any) -> tuple:
    if isinstance(error, dict):
        return (
            error["error_type"],
            error.get("entity"),
            error.get("attribute"),
            error.get("relationship"),
        )

    return (
        error.error_type,
        error.entity,
        error.attribute,
        error.relationship,
    )


def score(cases: list[dict[str, Any]], config: RuleConfig) -> Score:
    validator = RuleBasedValidator(config)
    result = Score()

    for case in cases:
        truth = case["ground_truth"]
        prediction = validator.validate(prepare_case_for_method(case))

        truth_types = {error["error_type"] for error in truth["errors"]}
        predicted_types = {error.error_type for error in prediction.errors}

        result.cases += 1
        result.runtime_ms.append(prediction.runtime_ms)
        result.validity += truth["valid"] == prediction.predicted_valid
        result.false_positives += (
            truth["valid"] and not prediction.predicted_valid
        )
        result.false_negatives += (
            not truth["valid"] and prediction.predicted_valid
        )

        exact = truth_types == predicted_types
        result.exact += exact
        result.located += exact and (
            sorted(map(location, truth["errors"]), key=repr)
            == sorted(map(location, prediction.errors), key=repr)
        )

        for label in truth_types | predicted_types:
            if label in truth_types and label in predicted_types:
                result.per_type[label]["detected"] += 1
            elif label in predicted_types:
                result.per_type[label]["extra"] += 1
            else:
                result.per_type[label]["missed"] += 1

    return result


def share(count: int, total: int) -> str:
    return f"{count} ({count / total:.1%})"


def print_overall(scores: dict[str, Score], total: Score) -> None:
    print("Overall (default configuration)")
    print(
        "split  cases  validity        exact-set       type+location   "
        "FP  FN  mean-ms"
    )

    for name, item in list(scores.items()) + [("all", total)]:
        mean = sum(item.runtime_ms) / len(item.runtime_ms)
        print(
            f"{name:5s}  {item.cases:5d}  "
            f"{share(item.validity, item.cases):14s}  "
            f"{share(item.exact, item.cases):14s}  "
            f"{share(item.located, item.cases):14s}  "
            f"{item.false_positives:2d}  {item.false_negatives:2d}  "
            f"{mean:.2f}"
        )

    print(f"slowest case: {max(total.runtime_ms):.1f} ms")


def print_per_type(total: Score) -> None:
    print("\nPer error type (all splits, default configuration)")
    print(f"{'error type':36s} detected extra missed precision recall f1")

    for label in sorted(ERROR_TYPES):
        counts = total.per_type[label]
        detected, extra, missed = (
            counts["detected"],
            counts["extra"],
            counts["missed"],
        )
        precision = detected / (detected + extra) if detected + extra else 0
        recall = detected / (detected + missed) if detected + missed else 0
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0
        )
        print(
            f"{label:36s} {detected:8d} {extra:5d} {missed:6d} "
            f"{precision:9.3f} {recall:6.3f} {f1:.3f}"
        )


def print_ablation(
    title: str,
    settings: list[tuple[str, RuleConfig]],
    data: dict[str, list[dict[str, Any]]],
) -> None:
    print(f"\n{title}")
    print(
        f"{'setting':46s} "
        "all: validity  exact  located  FP  FN | "
        "test: validity  exact  located"
    )

    for label, config in settings:
        total = Score()
        scores = {name: score(cases, config) for name, cases in data.items()}

        for item in scores.values():
            total.add(item)

        test = scores["test"]
        print(
            f"{label:46s} "
            f"{total.validity / total.cases:13.1%} "
            f"{total.exact / total.cases:6.1%} "
            f"{total.located / total.cases:8.1%} "
            f"{total.false_positives:3d} {total.false_negatives:3d} | "
            f"{test.validity / test.cases:14.1%} "
            f"{test.exact / test.cases:6.1%} "
            f"{test.located / test.cases:8.1%}"
        )


def main() -> None:
    data = {
        name: load_jsonl(ROOT / "data" / f"{name}.jsonl") for name in SPLITS
    }

    scores = {name: score(cases, DEFAULT) for name, cases in data.items()}
    total = Score()

    for item in scores.values():
        total.add(item)

    print_overall(scores, total)
    print_per_type(total)
    print_ablation("Settings ablation", SETTINGS, data)
    print_ablation(
        "Rule ablation (one rule switched off)",
        [
            (f"without {label}", DEFAULT.without_rules(label))
            for label in sorted(ERROR_TYPES)
        ],
        data,
    )


if __name__ == "__main__":
    main()
