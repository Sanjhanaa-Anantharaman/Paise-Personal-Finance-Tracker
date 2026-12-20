import csv
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.transaction import TransactionModel
from app.models.user import UserModel
from app.schemas.account import AccountCreate
from app.services import accounts

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "analytics_transactions.csv"


def _insert_transaction(
    db: Session,
    account_id: int,
    booked_date: date,
    amount_paise: int,
    description_raw: str,
    predicted_category: str,
    corrected_category: str | None = None,
) -> None:
    db.add(
        TransactionModel(
            account_id=account_id,
            booked_date=booked_date,
            amount_paise=amount_paise,
            description_raw=description_raw,
            merchant_clean=None,
            predicted_category=predicted_category,
            corrected_category=corrected_category,
            confidence=None,
            needs_review=False,
            category_source="ml",
            balance_paise=None,
            dedupe_hash=f"{account_id}-{booked_date}-{description_raw}",
        )
    )
    db.flush()


def test_monthly_spending_groups_only_owned_withdrawals_by_effective_category(
    auth_client: TestClient,
    user_b_headers: dict[str, str],
    db: Session,
):
    client = auth_client
    own_user = db.query(UserModel).filter_by(email="user-a@example.com").one()
    account = accounts.create(
        db,
        own_user.id,
        AccountCreate(name="Checking", bank_name="Example Bank"),
    )
    assert account is not None

    with FIXTURE_PATH.open(newline="") as fixture_file:
        for row in csv.DictReader(fixture_file):
            _insert_transaction(
                db,
                account.id,
                date.fromisoformat(row["booked_date"]),
                int(row["amount_paise"]),
                row["description_raw"],
                row["predicted_category"],
                row["corrected_category"] or None,
            )

    own_authorization = client.headers["Authorization"]
    client.headers.update(user_b_headers)
    other_user = db.query(UserModel).filter_by(email="user-b@example.com").one()
    other_account = accounts.create(
        db,
        other_user.id,
        AccountCreate(name="Checking", bank_name="Other Bank"),
    )
    assert other_account is not None
    _insert_transaction(
        db,
        other_account.id,
        date(2026, 11, 15),
        -999000,
        "OTHER USER SPENDING",
        "Food",
    )
    client.headers.update({"Authorization": own_authorization})

    response = client.get(
        "/analytics/monthly-spending",
        params={"year": 2026, "month": 11},
    )

    assert response.status_code == 200
    assert response.json() == {
        "year": 2026,
        "month": 11,
        "total_spending": 200000,
        "categories": [
            {"category": "Food", "amount": 80000, "transaction_count": 2},
            {"category": "Shopping", "amount": 100000, "transaction_count": 1},
            {"category": "Transport", "amount": 20000, "transaction_count": 1},
        ],
    }


def test_monthly_spending_validates_month(auth_client: TestClient):
    response = auth_client.get(
        "/analytics/monthly-spending",
        params={"year": 2026, "month": 13},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"
