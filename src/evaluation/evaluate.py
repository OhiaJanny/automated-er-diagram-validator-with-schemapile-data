"""Central evaluation CLI for all ER-diagram validation methods.

The evaluator writes shared CSV metrics and publication-quality figures for
reporting and presentation. Metric definitions live in src.evaluation.metrics;
this module handles file alignment, validation, aggregation, and plotting.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from src.core.io import validate_prediction_dict
from src.evaluation.metrics import evaluate_method


# -----------------------------------------------------------------------------
# File loading / alignment
# -----------------------------------------------------------------------------


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    path = Path(path)
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON in {path} line {line_no}: {exc}") from exc
            if not isinstance(obj, dict):
                raise ValueError(f"{path} line {line_no} must contain a JSON object")
            rows.append(obj)
    if not rows:
        raise ValueError(f"{path} contains no records")
    return rows


def _index_unique(
    rows: Sequence[Mapping[str, Any]], *, source: str
) -> dict[str, Mapping[str, Any]]:
    indexed: dict[str, Mapping[str, Any]] = {}
    for row in rows:
        case_id = row.get("case_id")
        if not isinstance(case_id, str) or not case_id:
            raise ValueError(f"{source} contains a record with missing/invalid case_id")
        if case_id in indexed:
            raise ValueError(f"{source} contains duplicate case_id {case_id!r}")
        indexed[case_id] = row
    return indexed


def align_predictions(
    cases: Sequence[Mapping[str, Any]],
    predictions: Sequence[Mapping[str, Any]],
    *,
    source: str,
) -> list[Mapping[str, Any]]:
    case_index = _index_unique(cases, source="benchmark input")
    pred_index = _index_unique(predictions, source=source)

    expected = set(case_index)
    observed = set(pred_index)
    missing = sorted(expected - observed)
    extra = sorted(observed - expected)
    if missing or extra:
        parts: list[str] = []
        if missing:
            parts.append(f"missing {len(missing)} predictions (e.g. {missing[:5]})")
        if extra:
            parts.append(f"contains {len(extra)} unknown case IDs (e.g. {extra[:5]})")
        raise ValueError(f"{source}: " + "; ".join(parts))

    return [pred_index[str(case["case_id"])] for case in cases]


def validate_prediction_rows(
    predictions: Iterable[Mapping[str, Any]], *, source: str
) -> None:
    for index, pred in enumerate(predictions, start=1):
        try:
            validate_prediction_dict(dict(pred))
        except Exception as exc:
            raise ValueError(
                f"invalid prediction in {source} record {index}: {exc}"
            ) from exc


def _write_csv(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    if not rows:
        raise ValueError(f"refusing to write empty result file {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _check_output_paths(output_dir: Path, overwrite: bool) -> None:
    targets = [output_dir / "metrics.csv", output_dir / "per_error_metrics.csv"]
    if overwrite:
        return
    existing_nonempty = [
        path for path in targets if path.exists() and path.stat().st_size > 0
    ]
    if existing_nonempty:
        joined = ", ".join(str(path) for path in existing_nonempty)
        raise FileExistsError(
            f"result files already exist: {joined}; use --overwrite to replace them"
        )


# -----------------------------------------------------------------------------
# Publication-quality plotting
# -----------------------------------------------------------------------------


METHOD_ORDER = ("rule_based", "constraint_solver", "llm_based")
METHOD_LABELS = {
    "rule_based": "Rule-based",
    "constraint_solver": "Constraint solver",
    "llm_based": "LLM-based",
}

# Okabe-Ito color-blind-safe palette.
METHOD_COLORS = {
    "rule_based": "#0072B2",
    "constraint_solver": "#E69F00",
    "llm_based": "#009E73",
}

METHOD_MARKERS = {
    "rule_based": "o",
    "constraint_solver": "s",
    "llm_based": "D",
}

# Official E01-E07 taxonomy order used consistently in reports and figures.
ERROR_ORDER = (
    "FK_TARGET_NOT_KEY",
    "FK_WRONG_ENTITY",
    "COMPOSITE_FK_INCOMPLETE",
    "CARDINALITY_UNIQUENESS_CONFLICT",
    "PARTICIPATION_OPTIONALITY_CONFLICT",
    "IDENTIFYING_RELATIONSHIP_KEY_ERROR",
    "MISSING_REQUIRED_RELATIONSHIP",
)

ERROR_LABELS = {
    "FK_TARGET_NOT_KEY": "FK target not key",
    "FK_WRONG_ENTITY": "Wrong FK entity",
    "COMPOSITE_FK_INCOMPLETE": "Composite FK incomplete",
    "CARDINALITY_UNIQUENESS_CONFLICT": "Cardinality–uniqueness",
    "PARTICIPATION_OPTIONALITY_CONFLICT": "Participation–optionality",
    "IDENTIFYING_RELATIONSHIP_KEY_ERROR": "Identifying-key error",
    "MISSING_REQUIRED_RELATIONSHIP": "Missing relationship",
}


def _ordered_methods(metrics_rows: Sequence[Mapping[str, Any]]) -> list[str]:
    observed = {str(row["method"]) for row in metrics_rows}
    ordered = [method for method in METHOD_ORDER if method in observed]
    ordered.extend(sorted(observed - set(ordered)))
    return ordered


def _method_row_map(
    metrics_rows: Sequence[Mapping[str, Any]],
) -> dict[str, Mapping[str, Any]]:
    return {str(row["method"]): row for row in metrics_rows}


def _save_figure(fig: Any, figures_dir: Path, stem: str) -> None:
    """Save high-resolution PNG plus vector PDF for reports/slides."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(
        figures_dir / f"{stem}.png",
        dpi=300,
        bbox_inches="tight",
        facecolor="white",
    )
    fig.savefig(
        figures_dir / f"{stem}.pdf",
        bbox_inches="tight",
        facecolor="white",
    )


def _configure_matplotlib() -> None:
    import matplotlib as mpl

    mpl.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#333333",
            "axes.labelcolor": "#222222",
            "axes.titleweight": "semibold",
            "axes.titlesize": 13,
            "axes.labelsize": 11,
            "xtick.color": "#333333",
            "ytick.color": "#333333",
            "font.size": 10,
            "legend.frameon": False,
            "grid.color": "#D9D9D9",
            "grid.linewidth": 0.7,
            "grid.alpha": 0.65,
            "savefig.dpi": 300,
        }
    )


def _plot_overall_performance(
    metrics_rows: Sequence[Mapping[str, Any]], figures_dir: Path
) -> None:
    """Horizontal dot plot for the most informative overall metrics."""
    import matplotlib.pyplot as plt

    methods = _ordered_methods(metrics_rows)
    rows = _method_row_map(metrics_rows)

    metrics = [
        ("accuracy", "Accuracy"),
        ("f1", "Validity F1"),
        ("macro_f1", "Macro-F1"),
        ("mcc", "MCC"),
        ("exact_type_set_accuracy", "Exact error-type set"),
        ("localization_accuracy", "Localization accuracy"),
    ]

    fig, ax = plt.subplots(figsize=(9.2, 5.8))
    base_y = list(range(len(metrics)))
    offsets = {
        method: offset
        for method, offset in zip(methods, [-0.18, 0.0, 0.18][: len(methods)])
    }

    values = [float(rows[m][key]) for m in methods for key, _ in metrics]
    x_min = -1.05 if min(values) < 0 else 0.0

    for method in methods:
        ys = [y + offsets[method] for y in base_y]
        xs = [float(rows[method][key]) for key, _ in metrics]
        ax.scatter(
            xs,
            ys,
            s=68,
            marker=METHOD_MARKERS.get(method, "o"),
            color=METHOD_COLORS.get(method),
            edgecolor="white",
            linewidth=0.8,
            label=METHOD_LABELS.get(method, method),
            zorder=3,
        )
        for x, y in zip(xs, ys):
            shift = 0.018 if x < 0.95 else -0.018
            ha = "left" if x < 0.95 else "right"
            ax.text(
                x + shift,
                y,
                f"{x:.3f}",
                va="center",
                ha=ha,
                fontsize=8.5,
                color="#333333",
            )

    ax.set_yticks(base_y, [label for _, label in metrics])
    ax.invert_yaxis()
    ax.set_xlim(x_min, 1.05)
    ax.set_xlabel("Score")
    ax.set_title("Overall validation performance", loc="left", pad=12)
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.legend(
        ncol=max(1, len(methods)),
        loc="upper center",
        bbox_to_anchor=(0.5, -0.13),
        columnspacing=1.6,
        handletextpad=0.5,
    )
    fig.subplots_adjust(bottom=0.20, top=0.92, left=0.22, right=0.98)
    _save_figure(fig, figures_dir, "01_overall_performance")
    plt.close(fig)


def _plot_per_error_heatmap(
    metrics_rows: Sequence[Mapping[str, Any]],
    per_error_rows: Sequence[Mapping[str, Any]],
    figures_dir: Path,
) -> None:
    """Annotated heatmap of per-error F1 by method."""
    import matplotlib.pyplot as plt
    import numpy as np

    methods = _ordered_methods(metrics_rows)

    # Always display the seven error classes in the project's official E01-E07
    # taxonomy order. Any unexpected future labels are appended afterward so
    # the plotting code remains forward-compatible.
    observed_labels = {str(row["error_type"]) for row in per_error_rows}
    labels = [label for label in ERROR_ORDER if label in observed_labels]
    labels.extend(sorted(observed_labels - set(labels)))

    lookup = {
        (str(row["error_type"]), str(row["method"])): float(row["f1"])
        for row in per_error_rows
    }
    matrix = np.array(
        [[lookup[(label, method)] for method in methods] for label in labels],
        dtype=float,
    )

    fig, ax = plt.subplots(figsize=(8.2, 6.0))
    image = ax.imshow(matrix, vmin=0.0, vmax=1.0, cmap="YlGnBu", aspect="auto")

    ax.set_xticks(
        range(len(methods)),
        [METHOD_LABELS.get(method, method) for method in methods],
    )
    ax.set_yticks(
        range(len(labels)),
        [ERROR_LABELS.get(label, label) for label in labels],
    )
    ax.set_title("Per-error detection performance", loc="left", pad=12)
    ax.set_xlabel("Validation method")
    ax.set_ylabel("Error class")

    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            value = matrix[i, j]
            text_color = "white" if value >= 0.62 else "#222222"
            ax.text(
                j,
                i,
                f"{value:.3f}",
                ha="center",
                va="center",
                fontsize=9,
                fontweight="semibold",
                color=text_color,
            )

    cbar = fig.colorbar(image, ax=ax, fraction=0.035, pad=0.03)
    cbar.set_label("F1 score")
    ax.tick_params(axis="x", rotation=0)
    ax.spines[:].set_visible(False)
    fig.tight_layout()
    _save_figure(fig, figures_dir, "02_per_error_f1_heatmap")
    plt.close(fig)


def _plot_confusion_matrices(
    metrics_rows: Sequence[Mapping[str, Any]], figures_dir: Path
) -> None:
    """Three-panel row-normalized validity confusion matrices.

    Counts and within-gold-class percentages are shown in every cell.
    """
    import matplotlib.pyplot as plt
    import numpy as np

    methods = _ordered_methods(metrics_rows)
    rows = _method_row_map(metrics_rows)

    fig, axes = plt.subplots(
        1,
        len(methods),
        figsize=(4.4 * len(methods), 4.2),
        sharex=True,
        sharey=True,
        constrained_layout=True,
    )
    if len(methods) == 1:
        axes = [axes]

    last_image = None
    for ax, method in zip(axes, methods):
        row = rows[method]
        counts = np.array(
            [
                [int(row["tn"]), int(row["fp"])],
                [int(row["fn"]), int(row["tp"])],
            ],
            dtype=int,
        )
        denominators = counts.sum(axis=1, keepdims=True)
        normalized = np.divide(
            counts,
            denominators,
            out=np.zeros_like(counts, dtype=float),
            where=denominators != 0,
        )

        last_image = ax.imshow(
            normalized,
            vmin=0.0,
            vmax=1.0,
            cmap="Blues",
            aspect="equal",
        )

        for r in range(2):
            for c in range(2):
                pct = normalized[r, c]
                color = "white" if pct >= 0.55 else "#222222"
                ax.text(
                    c,
                    r - 0.05,
                    f"{counts[r, c]}",
                    ha="center",
                    va="center",
                    fontsize=16,
                    fontweight="bold",
                    color=color,
                )
                ax.text(
                    c,
                    r + 0.17,
                    f"{pct:.1%}",
                    ha="center",
                    va="center",
                    fontsize=9.5,
                    color=color,
                )

        ax.set_title(METHOD_LABELS.get(method, method), pad=10)
        ax.set_xticks([0, 1], ["Predicted\nvalid", "Predicted\ninvalid"])
        ax.set_yticks([0, 1], ["Gold valid", "Gold invalid"])
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)

    axes[0].set_ylabel("Gold class")
    fig.suptitle(
        "Validity classification",
        fontsize=15,
        fontweight="semibold",
        x=0.055,
        ha="left",
    )
    if last_image is not None:
        cbar = fig.colorbar(last_image, ax=axes, shrink=0.82, pad=0.02)
        cbar.set_label("Within-class proportion")

    _save_figure(fig, figures_dir, "03_validity_confusion_matrices")
    plt.close(fig)


def _plot_sensitivity_specificity(
    metrics_rows: Sequence[Mapping[str, Any]], figures_dir: Path
) -> None:
    """Trade-off plot highlighting detection sensitivity versus false alarms."""
    import matplotlib.pyplot as plt

    methods = _ordered_methods(metrics_rows)
    rows = _method_row_map(metrics_rows)

    fig, ax = plt.subplots(figsize=(7.0, 6.2))

    for method in methods:
        specificity = float(rows[method]["specificity"])
        sensitivity = float(rows[method]["sensitivity"])
        ax.scatter(
            specificity,
            sensitivity,
            s=125,
            marker=METHOD_MARKERS.get(method, "o"),
            color=METHOD_COLORS.get(method),
            edgecolor="white",
            linewidth=1.0,
            zorder=3,
        )

        label_offsets = {
            "rule_based": (-18, 8),
            "constraint_solver": (-20, -26),
            "llm_based": (14, -14),
        }
        offset = label_offsets.get(method, (10, -10))
        ax.annotate(
            METHOD_LABELS.get(method, method),
            (specificity, sensitivity),
            xytext=offset,
            textcoords="offset points",
            ha="right" if offset[0] < 0 else "left",
            va="top",
            fontsize=10,
        )

    ax.set_xlim(0.0, 1.03)
    ax.set_ylim(0.0, 1.03)
    ax.set_xlabel("Specificity (correctly accepts valid designs)")
    ax.set_ylabel("Sensitivity (detects invalid designs)")
    ax.set_title("Detection trade-off", loc="left", pad=12)
    ax.grid(True)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _save_figure(fig, figures_dir, "04_sensitivity_specificity")
    plt.close(fig)


def _format_runtime_ms(value: float) -> str:
    if value >= 1000.0:
        return f"{value / 1000.0:.2f} s"
    if value >= 10.0:
        return f"{value:.1f} ms"
    if value >= 1.0:
        return f"{value:.2f} ms"
    return f"{value:.3f} ms"


def _plot_runtime_efficiency(
    metrics_rows: Sequence[Mapping[str, Any]], figures_dir: Path
) -> None:
    """Log-scale runtime summary using median, mean, and 95th percentile."""
    import matplotlib.pyplot as plt

    methods = _ordered_methods(metrics_rows)
    rows = _method_row_map(metrics_rows)
    y_positions = list(range(len(methods)))

    fig, ax = plt.subplots(figsize=(8.8, 4.6))

    for y, method in zip(y_positions, methods):
        median_ms = max(float(rows[method]["runtime_median_ms"]), 1e-6)
        mean_ms = max(float(rows[method]["runtime_mean_ms"]), 1e-6)
        p95_ms = max(float(rows[method]["runtime_p95_ms"]), 1e-6)

        ax.hlines(
            y,
            median_ms,
            p95_ms,
            color=METHOD_COLORS.get(method),
            linewidth=3,
            alpha=0.75,
            zorder=1,
        )
        ax.scatter(
            median_ms,
            y,
            s=85,
            marker="o",
            color=METHOD_COLORS.get(method),
            edgecolor="white",
            linewidth=0.8,
            zorder=3,
        )
        ax.scatter(
            mean_ms,
            y,
            s=80,
            marker="D",
            color=METHOD_COLORS.get(method),
            edgecolor="white",
            linewidth=0.8,
            zorder=3,
        )
        ax.scatter(
            p95_ms,
            y,
            s=90,
            marker="|",
            color=METHOD_COLORS.get(method),
            linewidth=2.0,
            zorder=3,
        )
        ax.text(
            p95_ms * 1.18,
            y,
            f"mean {_format_runtime_ms(mean_ms)}",
            va="center",
            fontsize=9,
            color="#333333",
        )

    ax.set_xscale("log")
    ax.set_yticks(
        y_positions,
        [METHOD_LABELS.get(method, method) for method in methods],
    )
    ax.invert_yaxis()
    ax.set_xlabel("Runtime per case (ms, logarithmic scale)")
    ax.set_title("Inference efficiency", loc="left", pad=12)
    ax.grid(axis="x", which="both")
    ax.grid(axis="y", visible=False)
    ax.spines[["top", "right", "left"]].set_visible(False)

    # Legend uses neutral markers because method identity is already encoded by row.
    from matplotlib.lines import Line2D

    legend_handles = [
        Line2D([0], [0], marker="o", color="none", markerfacecolor="#555555", markeredgecolor="white", markersize=8, label="Median"),
        Line2D([0], [0], marker="D", color="none", markerfacecolor="#555555", markeredgecolor="white", markersize=7, label="Mean"),
        Line2D([0], [0], marker="|", color="#555555", markersize=11, linewidth=0, label="95th percentile"),
    ]
    ax.legend(
        handles=legend_handles,
        ncol=3,
        loc="upper right",
        columnspacing=1.4,
        handletextpad=0.4,
    )

    fig.tight_layout()
    _save_figure(fig, figures_dir, "05_runtime_efficiency")
    plt.close(fig)


def _remove_legacy_figures(figures_dir: Path) -> None:
    """Remove figures generated by the earlier diagnostic plotting version."""
    legacy_stems = [
        "overall_metrics",
        "per_error_f1",
        "runtime_mean_ms",
        "confusion_matrix_rule_based",
        "confusion_matrix_constraint_solver",
        "confusion_matrix_llm_based",
    ]
    for stem in legacy_stems:
        for suffix in (".png", ".pdf"):
            path = figures_dir / f"{stem}{suffix}"
            if path.exists():
                path.unlink()


def _plot_results(
    metrics_rows: Sequence[Mapping[str, Any]],
    per_error_rows: Sequence[Mapping[str, Any]],
    figures_dir: Path,
) -> None:
    """Generate publication-quality report and presentation figures."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    _configure_matplotlib()
    _remove_legacy_figures(figures_dir)

    _plot_overall_performance(metrics_rows, figures_dir)
    _plot_per_error_heatmap(metrics_rows, per_error_rows, figures_dir)
    _plot_confusion_matrices(metrics_rows, figures_dir)
    _plot_sensitivity_specificity(metrics_rows, figures_dir)
    _plot_runtime_efficiency(metrics_rows, figures_dir)


# -----------------------------------------------------------------------------
# Evaluation orchestration / CLI
# -----------------------------------------------------------------------------


def evaluate_files(
    input_path: str | Path,
    prediction_paths: Sequence[str | Path],
    *,
    output_dir: str | Path = "results",
    overwrite: bool = False,
    make_figures: bool = True,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if not prediction_paths:
        raise ValueError("at least one prediction file is required")

    output_dir = Path(output_dir)
    _check_output_paths(output_dir, overwrite)
    cases = load_jsonl(input_path)
    _index_unique(cases, source="benchmark input")

    metrics_rows: list[dict[str, Any]] = []
    per_error_rows: list[dict[str, Any]] = []
    seen_methods: set[str] = set()

    for prediction_path in prediction_paths:
        prediction_path = Path(prediction_path)
        predictions = load_jsonl(prediction_path)
        validate_prediction_rows(predictions, source=str(prediction_path))
        aligned = align_predictions(cases, predictions, source=str(prediction_path))
        overall, per_error = evaluate_method(cases, aligned)
        method = str(overall["method"])
        if method in seen_methods:
            raise ValueError(f"multiple prediction files supplied for method {method!r}")
        seen_methods.add(method)
        metrics_rows.append(overall)
        per_error_rows.extend(per_error)

    _write_csv(output_dir / "metrics.csv", metrics_rows)
    _write_csv(output_dir / "per_error_metrics.csv", per_error_rows)

    if make_figures:
        _plot_results(metrics_rows, per_error_rows, output_dir / "figures")

    return metrics_rows, per_error_rows


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Evaluate ER-validator predictions against benchmark ground truth."
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Labeled benchmark JSONL file, e.g. data/test.jsonl",
    )
    parser.add_argument(
        "--predictions",
        nargs="+",
        required=True,
        help="One or more complete prediction JSONL files",
    )
    parser.add_argument(
        "--output-dir",
        default="results",
        help="Directory for CSV results and figures",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace existing non-empty result CSV files",
    )
    parser.add_argument(
        "--no-figures",
        action="store_true",
        help="Skip figure generation",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    metrics_rows, _ = evaluate_files(
        args.input,
        args.predictions,
        output_dir=args.output_dir,
        overwrite=args.overwrite,
        make_figures=not args.no_figures,
    )

    print(f"Evaluated {len(metrics_rows)} method(s).")
    print(f"Wrote {Path(args.output_dir) / 'metrics.csv'}")
    print(f"Wrote {Path(args.output_dir) / 'per_error_metrics.csv'}")
    if not args.no_figures:
        print(f"Wrote publication figures under {Path(args.output_dir) / 'figures'}")
    for row in metrics_rows:
        print(
            f"  {row['method']}: accuracy={row['accuracy']:.3f}, "
            f"F1={row['f1']:.3f}, macro-F1={row['macro_f1']:.3f}, "
            f"MCC={row['mcc']:.3f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
