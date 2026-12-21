import csv
from datetime import date, timedelta
from pathlib import Path

import pytest

from src.categorizer.train import load_training_data, train_model


def write_labeled_csv(path: Path) -> None:
    rows = [
        ("2026-01-08", "swiggy dinner", "Food"),
        ("2026-01-02", "uber ride", "Transport"),
        ("2026-01-01", "swiggy lunch", "Food"),
        ("2026-01-07", "uber trip", "Transport"),
        ("2026-01-04", "swiggy snacks", "Food"),
        ("2026-01-03", "uber commute", "Transport"),
        ("2026-01-06", "swiggy meal", "Food"),
        ("2026-01-05", "uber cab", "Transport"),
        ("2026-01-09", "zxqv unseen merchant", "Food"),
        ("2026-01-10", "qwzz unknown ride", "Transport"),
    ]
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["date", "narration", "category"])
        writer.writerows(rows)


def test_load_training_data_cleans_and_sorts_by_date(tmp_path: Path):
    csv_path = tmp_path / "labels.csv"
    write_labeled_csv(csv_path)

    narrations, categories = load_training_data(csv_path)

    assert narrations[0] == "swiggy lunch"
    assert categories[0] == "Food"
    assert narrations[-1] == "qwzz unknown ride"


def test_train_model_saves_pipeline_fitted_only_on_training_rows(tmp_path: Path):
    csv_path = tmp_path / "labels.csv"
    model_path = tmp_path / "models" / "categorizer.joblib"
    write_labeled_csv(csv_path)

    model, accuracy = train_model(csv_path, model_path)

    vocabulary = model.named_steps["tfidf"].vocabulary_
    assert model_path.is_file()
    assert "zxq" not in vocabulary
    assert 0 <= accuracy <= 1


def test_load_training_data_requires_labeled_columns(tmp_path: Path):
    csv_path = tmp_path / "unlabeled.csv"
    csv_path.write_text("date,narration\n2026-01-01,swiggy lunch\n", encoding="utf-8")

    with pytest.raises(ValueError, match="category"):
        load_training_data(csv_path)


def test_load_synthetic_labeled_dataset(tmp_path: Path):
    csv_path = tmp_path / "synthetic_labels.csv"
    expected_categories = (
        "Education",
        "Transfers",
        "Other",
        "Groceries",
        "Food & Dining",
        "Housing & Utilities",
        "Transport",
        "Financial Charges",
        "Shopping",
        "Entertainment",
        "Healthcare",
        "Income",
    )
    with csv_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["date", "narration", "category"])
        for index in range(600):
            booked_date = date(2026, 1, 1) + timedelta(days=index)
            category = expected_categories[index % len(expected_categories)]
            writer.writerow(
                [booked_date.isoformat(), f"synthetic transaction {index}", category]
            )

    narrations, categories = load_training_data(csv_path)

    assert len(narrations) == 600
    assert len(categories) == 600
    assert set(categories) == set(expected_categories)
