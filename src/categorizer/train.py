import argparse
import csv
from datetime import date, datetime
from pathlib import Path

from joblib import dump
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score
from sklearn.pipeline import Pipeline

from app.ml.preprocessing import preprocess_text

DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parents[2]
    / "app"
    / "ml"
    / "artifacts"
    / "transaction_model.joblib"
)


def load_training_data(
    csv_path: Path,
) -> tuple[list[str], list[str]]:
    examples: list[tuple[date, str, str]] = []

    with csv_path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames is None:
            raise ValueError(
                "Training CSV is empty; expected date, narration, category"
            )

        headers = {
            header.strip().lower(): header
            for header in reader.fieldnames
            if header is not None
        }
        missing_headers = {"date", "category"} - headers.keys()
        text_header = headers.get("narration") or headers.get("particulars")
        if text_header is None:
            missing_headers.add("narration or particulars")
        if missing_headers:
            missing = ", ".join(sorted(missing_headers))
            raise ValueError(
                f"Training CSV needs date, narration or particulars, and category "
                f"columns; missing: {missing}"
            )
        assert text_header is not None

        for row_number, row in enumerate(reader, start=2):
            date_text = (row.get(headers["date"]) or "").strip()
            narration = preprocess_text(row.get(text_header) or "")
            category = (row.get(headers["category"]) or "").strip()
            if not date_text or not narration or not category:
                raise ValueError(
                    f"Training CSV row {row_number} must have date, "
                    "narration, and category values"
                )
            try:
                try:
                    booked_date = date.fromisoformat(date_text)
                except ValueError:
                    booked_date = datetime.strptime(date_text, "%d-%m-%Y").date()
            except ValueError as exc:
                raise ValueError(
                    f"Training CSV row {row_number} has invalid date {date_text!r}; "
                    "use YYYY-MM-DD or DD-MM-YYYY"
                ) from exc
            examples.append((booked_date, narration, category))

    if len(examples) < 2:
        raise ValueError("Training CSV must contain at least two labeled rows")

    examples.sort(key=lambda example: example[0])
    return (
        [narration for _, narration, _ in examples],
        [category for _, _, category in examples],
    )


def build_model() -> Pipeline:
    return Pipeline(
        [
            (
                "tfidf",
                TfidfVectorizer(
                    analyzer="char",
                    ngram_range=(2, 5),
                    min_df=2,
                    max_features=20_000,
                ),
            ),
            (
                "classifier",
                LogisticRegression(max_iter=1000, class_weight="balanced"),
            ),
        ]
    )


def train_model(
    csv_path: Path,
    model_path: Path,
    test_fraction: float = 0.2,
) -> tuple[Pipeline, float]:
    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between 0 and 1")

    narrations, categories = load_training_data(csv_path)
    split_index = int(len(narrations) * (1 - test_fraction))
    if split_index < 2 or split_index >= len(narrations):
        raise ValueError(
            "Not enough labeled rows for the requested chronological split"
        )

    train_narrations = narrations[:split_index]
    train_categories = categories[:split_index]
    test_narrations = narrations[split_index:]
    test_categories = categories[split_index:]
    if len(set(train_categories)) < 2:
        raise ValueError(
            "The chronological training split must contain at least two categories"
        )

    model = build_model()
    model.fit(train_narrations, train_categories)
    accuracy = accuracy_score(test_categories, model.predict(test_narrations))

    model_path.parent.mkdir(parents=True, exist_ok=True)
    dump(model, model_path)
    return model, float(accuracy)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train a categorizer from manually labeled transactions."
    )
    parser.add_argument(
        "training_csv",
        type=Path,
        help="CSV with date,narration,category columns and reviewed labels",
    )
    parser.add_argument(
        "--model-output",
        type=Path,
        default=DEFAULT_MODEL_PATH,
    )
    parser.add_argument("--test-fraction", type=float, default=0.2)
    args = parser.parse_args()

    try:
        _, accuracy = train_model(
            args.training_csv,
            args.model_output,
            args.test_fraction,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    print(
        f"Model saved to {args.model_output}; chronological test accuracy: {accuracy:.3f}"
    )


if __name__ == "__main__":
    main()
