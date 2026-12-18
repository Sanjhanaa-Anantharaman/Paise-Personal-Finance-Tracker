from app.ml.predictor import preprocess_text as serving_preprocess_text
from app.ml.preprocessing import preprocess_text
from src.categorizer.train import preprocess_text as training_preprocess_text


def test_preprocess_text_removes_long_references_and_normalizes_text():
    assert (
        preprocess_text(
            "UPI/DR/618492017432/SWIGGY LIMITED/swiggy@ybl  "
            "REF: 000000101001"
        )
        == "upi dr swiggy limited swiggy ybl ref"
    )


def test_preprocess_text_preserves_short_and_merchant_numbers():
    assert preprocess_text("7-ELEVEN 24/7 STORE #42") == "7 eleven 24 7 store 42"


def test_training_and_serving_use_the_shared_preprocessor():
    assert training_preprocess_text is preprocess_text
    assert serving_preprocess_text is preprocess_text
