from pathlib import Path

from joblib import load
from sklearn.pipeline import Pipeline

from app.ml.predictor import (
    DEFAULT_CONFIDENCE_THRESHOLD,
    UNCATEGORIZED,
    predict_category,
)

DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parents[2]
    / "app"
    / "ml"
    / "artifacts"
    / "transaction_model.joblib"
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
    result = predict_category(model, particulars, confidence_threshold)
    if result["needs_review"]:
        return UNCATEGORIZED
    return result["predicted_category"]
