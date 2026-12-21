from typing import Literal, TypedDict

from sklearn.pipeline import Pipeline

from app.ml.preprocessing import preprocess_text
from app.ml.rules import categorize_by_rules

DEFAULT_CONFIDENCE_THRESHOLD = 0.44
UNCATEGORIZED = "Uncategorized"


class CategoryPrediction(TypedDict):
    predicted_category: str
    confidence: float | None
    needs_review: bool
    source: Literal["rule", "ml", "none"]


def predict_category(
    model: Pipeline,
    particulars: str,
    confidence_threshold: float = DEFAULT_CONFIDENCE_THRESHOLD,
) -> CategoryPrediction:
    if not 0 <= confidence_threshold <= 1:
        raise ValueError("confidence_threshold must be between 0 and 1")

    cleaned = preprocess_text(particulars)
    if not cleaned:
        return {
            "predicted_category": UNCATEGORIZED,
            "confidence": None,
            "needs_review": True,
            "source": "none",
        }

    rule_category = categorize_by_rules(cleaned)
    if rule_category != UNCATEGORIZED:
        return {
            "predicted_category": rule_category,
            "confidence": None,
            "needs_review": False,
            "source": "rule",
        }

    prediction = str(model.predict([cleaned])[0])
    probabilities = model.predict_proba([cleaned])[0]
    confidence = float(max(probabilities))
    return {
        "predicted_category": prediction,
        "confidence": confidence,
        "needs_review": confidence < confidence_threshold,
        "source": "ml",
    }
