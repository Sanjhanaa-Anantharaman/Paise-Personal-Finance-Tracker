import csv
from pathlib import Path

from src.categorizer.evaluate import evaluate_models


def test_evaluate_all_models_and_save_reports(tmp_path: Path):
    training_csv = tmp_path / "labels.csv"
    rows = [
        ("2026-01-01", "swiggy lunch", "Food & Dining"),
        ("2026-01-02", "uber ride", "Transport"),
        ("2026-01-03", "swiggy dinner", "Food & Dining"),
        ("2026-01-04", "uber commute", "Transport"),
        ("2026-01-05", "swiggy snack", "Food & Dining"),
        ("2026-01-06", "uber trip", "Transport"),
        ("2026-01-07", "swiggy meal", "Food & Dining"),
        ("2026-01-08", "uber cab", "Transport"),
        ("2026-01-09", "unknown store", "Food & Dining"),
        ("2026-01-10", "unknown ride", "Transport"),
    ]
    with training_csv.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["date", "particulars", "category"])
        writer.writerows(rows)

    output_dir = tmp_path / "reports"
    results = evaluate_models(training_csv, output_dir)

    assert set(results) == {"Rules", "TF-IDF + LR", "Hybrid"}
    assert all(0 <= result.coverage <= 1 for result in results.values())
    assert (output_dir / "results.csv").is_file()
    assert (output_dir / "per_category_metrics.csv").is_file()

    with (output_dir / "best_model_confusion_matrix.csv").open(
        encoding="utf-8", newline=""
    ) as file:
        matrix = list(csv.reader(file))
    assert "Uncategorized" in matrix[0]
