import pytest

from src.categorizer.rules import categorize_by_rules


@pytest.mark.parametrize(
    ("narration", "expected"),
    [
        ("UPI payment to SWIGGY", "Food"),
        ("amazon marketplace", "Shopping"),
        ("OLA RIDE", "Transport"),
        ("NETFLIX subscription", "Entertainment"),
        ("monthly salary", "Income"),
        ("unknown merchant", "Uncategorized"),
    ],
)
def test_categorize_by_rules(narration: str, expected: str):
    assert categorize_by_rules(narration) == expected
