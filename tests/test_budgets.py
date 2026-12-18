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
    category: str,
) -> None:
    db.add(
        TransactionModel(
            account_id=account_id,
            booked_date=booked_date,
            amount_paise=amount_paise,
            description_raw=description_raw,
            merchant_clean=None,
            predicted_category=category,
            corrected_category=None,
            confidence=None,
            needs_review=False,
            category_source="ml",
            balance_paise=None,
            dedupe_hash=f"{account_id}-{booked_date}-{description_raw}",
        )
    )
    db.flush()


def test_budgets_upsert_and_report_monthly_overspend(
    auth_client: TestClient,
    db: Session,
):
    user = db.query(UserModel).filter_by(email="user-a@example.com").one()
    account = accounts.create(
        db,
        user.id,
        AccountCreate(name="Checking", bank_name="Example Bank"),
    )
    assert account is not None
    _insert_transaction(db, account.id, date(2026, 11, 5), -450000, "Food", "Food")
    _insert_transaction(
        db, account.id, date(2026, 11, 6), -420000, "Shopping", "Shopping"
    )

    food = auth_client.put(
        "/budgets",
        json={"category": " Food ", "monthly_limit": 500000},
    )
    shopping = auth_client.put(
        "/budgets",
        json={"category": "Shopping", "monthly_limit": 300000},
    )
    assert food.status_code == shopping.status_code == 200
    assert food.json()["category"] == "Food"

    updated_food = auth_client.put(
        "/budgets",
        json={"category": "food", "monthly_limit": 500000},
    )
    assert updated_food.status_code == 200
    assert updated_food.json()["id"] == food.json()["id"]

    response = auth_client.get("/budgets", params={"year": 2026, "month": 11})

    assert response.status_code == 200
    assert response.json() == [
        {
            "category": "Food",
            "budget": 500000,
            "spent": 450000,
            "remaining": 50000,
            "overspent": False,
        },
        {
            "category": "Shopping",
            "budget": 300000,
            "spent": 420000,
            "remaining": -120000,
            "overspent": True,
        },
    ]


def test_budgets_are_isolated_by_user(
    auth_client: TestClient,
    user_b_headers: dict[str, str],
):
    own_authorization = auth_client.headers["Authorization"]
    created = auth_client.put(
        "/budgets",
        json={"category": "Food", "monthly_limit": 500000},
    )
    assert created.status_code == 200

    auth_client.headers.update(user_b_headers)
    assert (
        auth_client.get(
            "/budgets",
            params={"year": 2026, "month": 11},
        ).json()
        == []
    )
    other_user_budget = auth_client.put(
        "/budgets",
        json={"category": "Food", "monthly_limit": 200000},
    )
    assert other_user_budget.status_code == 200
    assert other_user_budget.json()["id"] != created.json()["id"]
    auth_client.headers.update({"Authorization": own_authorization})
    own_budgets = auth_client.get(
        "/budgets",
        params={"year": 2026, "month": 11},
    )
    assert own_budgets.json() == [
        {
            "category": "Food",
            "budget": 500000,
            "spent": 0,
            "remaining": 500000,
            "overspent": False,
        }
    ]
