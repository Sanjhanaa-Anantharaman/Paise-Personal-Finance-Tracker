import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)

from app.ml.predictor import (
    DEFAULT_CONFIDENCE_THRESHOLD,
    UNCATEGORIZED,
    predict_category,
)
from app.ml.rules import categorize_by_rules
from src.categorizer.train import build_model, load_training_data

CATEGORY_ALIASES = {"Food": "Food & Dining"}
MODEL_NAMES = ("Rules", "TF-IDF + LR", "Hybrid")
DEFAULT_REPORT_DIR = Path("reports/categorizer")


@dataclass(frozen=True)
class EvaluationResult:
    accuracy: float
    macro_f1: float
    coverage: float
    per_category: dict[str, tuple[float, float]]
    predictions: list[str]


def _evaluate_predictions(
    actual: list[str],
    predictions: list[str],
    categories: list[str],
) -> EvaluationResult:
    precision, recall, _, _ = precision_recall_fscore_support(
        actual,
        predictions,
        labels=categories,
        average=None,
        zero_division=0,
    )
    return EvaluationResult(
        accuracy=float(accuracy_score(actual, predictions)),
        macro_f1=float(
            f1_score(
                actual,
                predictions,
                labels=categories,
                average="macro",
                zero_division=0,
            )
        ),
        coverage=sum(label != UNCATEGORIZED for label in predictions) / len(predictions),
        per_category={
            category: (float(category_precision), float(category_recall))
            for category, category_precision, category_recall in zip(
                categories, precision, recall, strict=True
            )
        },
        predictions=predictions,
    )


def evaluate_models(
    csv_path: Path,
    output_dir: Path = DEFAULT_REPORT_DIR,
    test_fraction: float = 0.2,
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
) -> dict[str, EvaluationResult]:
    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between 0 and 1")
    if not 0 <= confidence_threshold <= 1:
        raise ValueError("confidence_threshold must be between 0 and 1")

    particulars, categories = load_training_data(csv_path)
    split_index = int(len(particulars) * (1 - test_fraction))
    if split_index < 2 or split_index >= len(particulars):
        raise ValueError("Not enough labeled rows for the requested chronological split")

    train_particulars = particulars[:split_index]
    train_categories = categories[:split_index]
    test_particulars = particulars[split_index:]
    test_categories = categories[split_index:]
    if len(set(train_categories)) < 2:
        raise ValueError(
            "The chronological training split must contain at least two categories"
        )

    model = build_model()
    model.fit(train_particulars, train_categories)
    categories_in_data = sorted(set(categories))

    raw_predictions = {
        "Rules": [categorize_by_rules(text) for text in test_particulars],
        "TF-IDF + LR": [str(label) for label in model.predict(test_particulars)],
        "Hybrid": [
            (
                UNCATEGORIZED
                if prediction["needs_review"]
                else prediction["predicted_category"]
            )
            for text in test_particulars
            for prediction in [
                predict_category(model, text, confidence_threshold)
            ]
        ],
    }
    results = {
        name: _evaluate_predictions(
            test_categories,
            [CATEGORY_ALIASES.get(label, label) for label in predictions],
            categories_in_data,
        )
        for name, predictions in raw_predictions.items()
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    _write_results(output_dir, results, categories_in_data)
    best_model = max(
        MODEL_NAMES,
        key=lambda name: (results[name].macro_f1, results[name].accuracy),
    )
    _write_confusion_matrix(
        output_dir / "best_model_confusion_matrix.csv",
        test_categories,
        results[best_model].predictions,
        categories_in_data,
    )
    _print_results(results, best_model, confidence_threshold)
    return results


def _write_results(
    output_dir: Path,
    results: dict[str, EvaluationResult],
    categories: list[str],
) -> None:
    with (output_dir / "results.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["Model", "Accuracy", "Macro-F1", "Coverage"])
        for model_name in MODEL_NAMES:
            result = results[model_name]
            writer.writerow(
                [
                    model_name,
                    f"{result.accuracy:.6f}",
                    f"{result.macro_f1:.6f}",
                    f"{result.coverage:.6f}",
                ]
            )

    with (output_dir / "per_category_metrics.csv").open(
        "w", encoding="utf-8", newline=""
    ) as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["Model", "Category", "Precision", "Recall"])
        for model_name in MODEL_NAMES:
            for category in categories:
                precision, recall = results[model_name].per_category[category]
                writer.writerow(
                    [model_name, category, f"{precision:.6f}", f"{recall:.6f}"]
                )


def _write_confusion_matrix(
    path: Path,
    actual: list[str],
    predictions: list[str],
    categories: list[str],
) -> None:
    labels = sorted(set(categories) | set(predictions) | {UNCATEGORIZED})
    matrix = confusion_matrix(actual, predictions, labels=labels)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["Actual / Predicted", *labels])
        for category, counts in zip(labels, matrix, strict=True):
            writer.writerow([category, *counts])


def _print_results(
    results: dict[str, EvaluationResult],
    best_model: str,
    confidence_threshold: float,
) -> None:
    print("| Model | Accuracy | Macro-F1 | Coverage |")
    print("| --- | ---: | ---: | ---: |")
    for model_name in MODEL_NAMES:
        result = results[model_name]
        print(
            f"| {model_name} | {result.accuracy:.3f} | "
            f"{result.macro_f1:.3f} | {result.coverage:.3f} |"
        )

    print("\nPer-category precision and recall:")
    print("| Model | Category | Precision | Recall |")
    print("| --- | --- | ---: | ---: |")
    for model_name in MODEL_NAMES:
        for category, (precision, recall) in results[model_name].per_category.items():
            print(
                f"| {model_name} | {category} | {precision:.3f} | {recall:.3f} |"
            )

    print(f"\nBest model by macro-F1 (accuracy breaks ties): {best_model}")
    print(
        f"Hybrid confidence threshold: {confidence_threshold:.3f}; "
        "Uncategorized predictions count as incorrect and reduce coverage."
    )
    if CATEGORY_ALIASES:
        aliases = ", ".join(
            f"{source} -> {target}" for source, target in CATEGORY_ALIASES.items()
        )
        print(f"Evaluation label aliases: {aliases}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate rules, TF-IDF + Logistic Regression, and hybrid models."
    )
    parser.add_argument(
        "training_csv",
        type=Path,
        help="Labeled CSV with date, particulars (or narration), and category columns",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_REPORT_DIR)
    parser.add_argument("--test-fraction", type=float, default=0.2)
    parser.add_argument(
        "--confidence-threshold",
        type=float,
        default=DEFAULT_CONFIDENCE_THRESHOLD,
    )
    args = parser.parse_args()

    try:
        evaluate_models(
            args.training_csv,
            args.output_dir,
            args.test_fraction,
            args.confidence_threshold,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()