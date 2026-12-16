from pathlib import Path

from joblib import load
from sklearn.pipeline import Pipeline

from src.categorizer.clean_text import clean_narration
from src.categorizer.rules import categorize_by_rules

DEFAULT_CONFIDENCE_THRESHOLD = 0.65
UNCATEGORIZED = "Uncategorized"
DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parents[2] / "models" / "transaction_categorizer.joblib"
)


def load_model(model_path: Path = DEFAULT_MODEL_PATH) -> Pipeline:
    model = load(model_path)
    if (
        not isinstance(model, Pipeline)
        or not hasattr(model, "predict_proba")
        or not hasattr(model, "classes_")
    ):
        raise TypeError(f"Model at {model_path} is not a fitted classifier pipeline")
    return model


def categorize_transaction(
    particulars: str,
    model: Pipeline,
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
) -> str:
    if not 0 <= confidence_threshold <= 1:
        raise ValueError("confidence_threshold must be between 0 and 1")

    cleaned = clean_narration(particulars)
    if not cleaned:
        return UNCATEGORIZED

    rule_category = categorize_by_rules(cleaned)
    if rule_category != UNCATEGORIZED:
        return rule_category

    probabilities = model.predict_proba([cleaned])[0]
    best_index = max(range(len(probabilities)), key=lambda index: probabilities[index])
    if probabilities[best_index] >= confidence_threshold:
        return str(model.classes_[best_index])
    return UNCATEGORIZED