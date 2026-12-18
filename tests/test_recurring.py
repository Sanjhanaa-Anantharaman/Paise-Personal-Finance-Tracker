from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.transaction import TransactionModel
from app.models.user import UserModel
from app.schemas.account import AccountCreate
from app.services import accounts


def _insert_transaction(
    db: Session,
    account_id: int,
    booked_date: date,
    amount_paise: int,
    description_raw: str,
    merchant_clean: str,
) -> None:
    db.add(
        TransactionModel(
            account_id=account_id,
            booked_date=booked_date,
            amount_paise=amount_paise,
            description_raw=description_raw,
            merchant_clean=merchant_clean,
            predicted_category="Subscriptions",
            corrected_category=None,
            confidence=None,
            needs_review=False,
            category_source="ml",
            balance_paise=None,
            dedupe_hash=f"{account_id}-{booked_date}-{description_raw}",
        )
    )
    db.flush()


def test_recurring_payments_detect_regular_amounts_and_keep_negative_example(
    auth_client: TestClient,
    user_b_headers: dict[str, str],
    db: Session,
):
    user = db.query(UserModel).filter_by(email="user-a@example.com").one()
    account = accounts.create(
        db,
        user.id,
        AccountCreate(name="Checking", bank_name="Example Bank"),
    )
    assert account is not None
    for booked_date, amount, merchant in (
        (date(2026, 1, 5), -64900, "Netflix"),
        (date(2026, 2, 5), -65900, "NETFLIX!"),
        (date(2026, 3, 5), -64000, "netflix"),
        (date(2026, 4, 5), -64900, "Netflix"),
    ):
        _insert_transaction(
            db, account.id, booked_date, amount, "Netflix monthly", merchant
        )
    for booked_date, amount in (
        (date(2026, 1, 5), -120000),
        (date(2026, 2, 18), -350000),
        (date(2026, 3, 2), -80000),
    ):
        _insert_transaction(
            db, account.id, booked_date, amount, "Amazon purchase", "AMAZON"
        )
    for booked_date, amount in (
        (date(2026, 5, 1), -10000),
        (date(2026, 5, 8), -11000),
        (date(2026, 5, 15), -10500),
    ):
        _insert_transaction(
            db, account.id, booked_date, amount, "Weekly payment", "WEEKLY BILL"
        )
    for booked_date in (
        date(2024, 1, 5),
        date(2025, 1, 5),
        date(2026, 1, 5),
    ):
        _insert_transaction(
            db,
            account.id,
            booked_date,
            -250000,
            "Annual payment",
            "YEARLY BILL",
        )
    _insert_transaction(
        db,
        account.id,
        date(2026, 4, 5),
        64900,
        "Netflix refund",
        "NETFLIX",
    )

    own_authorization = auth_client.headers["Authorization"]
    auth_client.headers.update(user_b_headers)
    other_user = db.query(UserModel).filter_by(email="user-b@example.com").one()
    other_account = accounts.create(
        db,
        other_user.id,
        AccountCreate(name="Checking", bank_name="Other Bank"),
    )
    assert other_account is not None
    _insert_transaction(
        db, other_account.id, date(2026, 1, 5), -64900, "Netflix monthly", "NETFLIX"
    )
    auth_client.headers.update({"Authorization": own_authorization})

    response = auth_client.get("/analytics/recurring-payments")

    assert response.status_code == 200
    payments = {payment["merchant"]: payment for payment in response.json()}
    assert set(payments) == {
        "AMAZON",
        "NETFLIX",
        "WEEKLY BILL",
        "YEARLY BILL",
    }
    assert payments["NETFLIX"]["frequency"] == "monthly"
    assert payments["NETFLIX"]["average_amount"] == 64925
    assert payments["NETFLIX"]["occurrences"] == 4
    assert payments["NETFLIX"]["likely_recurring"] is True
    assert len(payments["NETFLIX"]["transactions"]) == 4
    assert payments["AMAZON"]["frequency"] is None
    assert payments["AMAZON"]["likely_recurring"] is False
    assert payments["AMAZON"]["occurrences"] == 3
    assert payments["WEEKLY BILL"]["frequency"] == "weekly"
    assert payments["WEEKLY BILL"]["likely_recurring"] is True
    assert payments["YEARLY BILL"]["frequency"] == "yearly"
    assert payments["YEARLY BILL"]["likely_recurring"] is True
