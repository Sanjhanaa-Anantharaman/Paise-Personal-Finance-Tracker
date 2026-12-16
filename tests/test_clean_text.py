from src.categorizer.clean_text import clean_narration


def test_clean_narration_removes_long_references_and_normalizes_text():
    assert (
        clean_narration(
            "UPI/DR/618492017432/SWIGGY LIMITED/swiggy@ybl  "
            "REF: 000000101001"
        )
        == "upi dr swiggy limited swiggy ybl ref"
    )


def test_clean_narration_preserves_short_and_merchant_numbers():
    assert clean_narration("7-ELEVEN 24/7 STORE #42") == "7 eleven 24 7 store 42"
