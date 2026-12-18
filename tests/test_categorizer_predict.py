import pytest

from app.ml.predictor import predict_category
from src.categorizer.predict import categorize_transaction


class StubModel:
    classes_ = ("Food & Dining", "Transport")

    def __init__(self, probabilities: list[float]):
        self.probabilities = probabilities
        self.seen: list[str] | None = None

    def predict_proba(self, narrations: list[str]) -> list[list[float]]:
        self.seen = narrations
        return [self.probabilities]

    def predict(self, narrations: list[str]) -> list[str]:
        self.seen = narrations
        return [self.classes_[self.probabilities.index(max(self.probabilities))]]


def test_predict_category_returns_rule_match_without_model_confidence():
    model = StubModel([0.1, 0.9])

    result = predict_category(model, "UPI/DR/123456/SWIGGY")

    assert result == {
        "predicted_category": "Food",
        "confidence": None,
        "needs_review": False,
        "source": "rule",
    }
    assert model.seen is None


def test_predict_category_returns_ml_prediction_and_probability():
    model = StubModel([0.8, 0.2])

    result = predict_category(model, "UNKNOWN/STORE/123456789")

    assert result == {
        "predicted_category": "Food & Dining",
        "confidence": 0.8,
        "needs_review": False,
        "source": "ml",
    }
    assert model.seen == ["unknown store"]


def test_predict_category_abstains_below_threshold():
    result = predict_category(
        StubModel([0.6, 0.4]),
        "unknown merchant",
        confidence_threshold=0.65,
    )

    assert result == {
        "predicted_category": "Food & Dining",
        "confidence": 0.6,
        "needs_review": True,
        "source": "ml",
    }


def test_rules_take_precedence_over_model_prediction():
    model = StubModel([0.1, 0.9])

    result = categorize_transaction("UPI/DR/123456/SWIGGY", model)

    assert result == "Food"
    assert model.seen is None


def test_confident_model_prediction_uses_cleaned_particulars():
    model = StubModel([0.8, 0.2])

    result = categorize_transaction("UNKNOWN/STORE/123456789", model)

    assert result == "Food & Dining"
    assert model.seen == ["unknown store"]


def test_low_confidence_returns_uncategorized():
    model = StubModel([0.6, 0.4])

    result = categorize_transaction("unknown merchant", model, 0.65)

    assert result == "Uncategorized"


def test_threshold_is_configurable_and_inclusive():
    model = StubModel([0.7, 0.3])

    assert (
        categorize_transaction(
            "unknown merchant",
            model,
            confidence_threshold=0.7,
        )
        == "Food & Dining"
    )


def test_invalid_threshold_raises_value_error():
    with pytest.raises(ValueError, match="between 0 and 1"):
        categorize_transaction("unknown merchant", StubModel([1.0, 0.0]), 1.1)
