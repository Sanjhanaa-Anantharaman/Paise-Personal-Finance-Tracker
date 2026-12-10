import hashlib
from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.category import CategoryModel
from app.models.user import UserModel
from app.schemas.account import AccountCreate
from app.schemas.transaction import TransactionCreate
from app.services import accounts, transactions


def create_user(db: Session, email: str) -> UserModel:
    user = UserModel(email=email, password_hashed="hashed")
    db.add(user)
    db.commit()
    return user


def create_transaction(
    db: Session,
    user_id: int,
    account_id: int,
    booked_date: date,
    amount_paise: int,
    description_raw: str,
):
    return transactions.create(
        db,
        user_id,
        account_id,
        TransactionCreate(
            booked_date=booked_date,
            amount_paise=amount_paise,
            description_raw=description_raw,
        ),
    )


def test_create_checks_account_ownership_and_builds_dedupe_hash(db: Session):
    owner = create_user(db, "owner@example.com")
    other_user = create_user(db, "other@example.com")
    account = accounts.create(
        db,
        owner.id,
        AccountCreate(name="Checking", bank_name="Example Bank"),
    )
    data = TransactionCreate(
        booked_date=date(2026, 12, 7),
        amount_paise=-1250,
        description_raw="Coffee",
    )

    assert transactions.create(db, other_user.id, account.id, data) is None

    transaction = transactions.create(db, owner.id, account.id, data)
    assert transaction is not None
    assert (
        transaction.dedupe_hash
        == hashlib.sha256(b"2026-12-07|-1250|Coffee").hexdigest()
    )
    assert transactions.get(db, owner.id, transaction.id) is not None
    assert transactions.get(db, other_user.id, transaction.id) is None
    assert transactions.set_category(db, other_user.id, transaction.id, None) is None


def test_list_filters_orders_and_paginates_owned_transactions(db: Session):
    owner = create_user(db, "owner@example.com")
    other_user = create_user(db, "other@example.com")
    first_account = accounts.create(
        db,
        owner.id,
        AccountCreate(name="Checking", bank_name="Example Bank"),
    )
    second_account = accounts.create(
        db,
        owner.id,
        AccountCreate(name="Savings", bank_name="Example Bank"),
    )
    other_account = accounts.create(
        db,
        other_user.id,
        AccountCreate(name="Checking", bank_name="Other Bank"),
    )
    category = CategoryModel(user_id=owner.id, name="Food")
    db.add(category)
    db.commit()

    first = create_transaction(
        db, owner.id, first_account.id, date(2026, 12, 5), -500, "First"
    )
    categorized = create_transaction(
        db, owner.id, first_account.id, date(2026, 12, 6), -750, "Second"
    )
    latest = create_transaction(
        db, owner.id, second_account.id, date(2026, 12, 6), -1000, "Third"
    )
    create_transaction(
        db, other_user.id, other_account.id, date(2026, 12, 7), -1250, "Other"
    )
    assert first is not None
    assert categorized is not None
    assert latest is not None

    updated = transactions.set_category(db, owner.id, categorized.id, category.id)
    assert updated is not None
    assert updated.category_source == "user"

    page = transactions.list_for_user(db, owner.id, None, None, None, 2, 0)
    assert [item.id for item in page] == [latest.id, categorized.id]
    next_page = transactions.list_for_user(db, owner.id, None, None, None, 2, 2)
    assert [item.id for item in next_page] == [first.id]

    filtered = transactions.list_for_user(
        db,
        owner.id,
        date(2026, 12, 6),
        date(2026, 12, 6),
        category.id,
        10,
        0,
    )
    assert [item.id for item in filtered] == [categorized.id]


def test_transaction_api_routes_and_filters(
    auth_client: TestClient,
    user_b_headers: dict[str, str],
    db: Session,
):
    client = auth_client
    user_a = db.query(UserModel).filter_by(email="user-a@example.com").one()

    account_response = client.post(
        "/accounts",
        json={"name": "Checking", "bank_name": "Example Bank"},
    )
    assert account_response.status_code == 201
    account_id = account_response.json()["id"]

    user_a_authorization = client.headers["Authorization"]
    client.headers.update(user_b_headers)
    other_account_response = client.post(
        "/accounts",
        json={"name": "Checking", "bank_name": "Other Bank"},
    )
    client.headers.update({"Authorization": user_a_authorization})
    assert other_account_response.status_code == 201
    other_account_id = other_account_response.json()["id"]

    food = CategoryModel(user_id=user_a.id, name="Food")
    travel = CategoryModel(user_id=user_a.id, name="Travel")
    db.add_all([food, travel])
    db.commit()
    db.refresh(food)
    db.refresh(travel)

    missing_field = client.post(
        f"/accounts/{account_id}/transactions",
        json={"booked_date": "2026-12-01", "description_raw": "Missing amount"},
    )
    assert missing_field.status_code == 422
    other_account_create = client.post(
        f"/accounts/{other_account_id}/transactions",
        json={
            "booked_date": "2026-12-01",
            "amount_paise": -100,
            "description_raw": "Wrong owner",
        },
    )
    assert other_account_create.status_code == 404

    first = client.post(
        f"/accounts/{account_id}/transactions",
        json={
            "booked_date": "2026-12-01",
            "amount_paise": -100,
            "description_raw": "First",
        },
    )
    second = client.post(
        f"/accounts/{account_id}/transactions",
        json={
            "booked_date": "2026-12-02",
            "amount_paise": -200,
            "description_raw": "Second",
        },
    )
    third = client.post(
        f"/accounts/{account_id}/transactions",
        json={
            "booked_date": "2026-12-03",
            "amount_paise": -300,
            "description_raw": "Third",
        },
    )
    assert first.status_code == second.status_code == third.status_code == 201
    first_id = first.json()["id"]
    second_id = second.json()["id"]
    third_id = third.json()["id"]

    assert (
        client.patch(
            f"/transactions/{first_id}",
            json={"category_id": travel.id},
        ).status_code
        == 200
    )
    patched = client.patch(
        f"/transactions/{second_id}",
        json={"category_id": food.id},
    )
    assert patched.status_code == 200
    assert patched.json()["category_source"] == "user"

    client.headers.update(user_b_headers)
    other_transaction_response = client.post(
        f"/accounts/{other_account_id}/transactions",
        json={
            "booked_date": "2026-12-04",
            "amount_paise": -400,
            "description_raw": "Other user",
        },
    )
    client.headers.update({"Authorization": user_a_authorization})
    assert other_transaction_response.status_code == 201
    other_transaction_id = other_transaction_response.json()["id"]

    listed = client.get("/transactions")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [third_id, second_id, first_id]

    from_date = client.get("/transactions", params={"date_from": "2026-12-02"})
    assert [item["id"] for item in from_date.json()] == [third_id, second_id]
    to_date = client.get("/transactions", params={"date_to": "2026-12-02"})
    assert [item["id"] for item in to_date.json()] == [second_id, first_id]
    category_filter = client.get(
        "/transactions",
        params={"category_id": food.id},
    )
    assert [item["id"] for item in category_filter.json()] == [second_id]

    page = client.get("/transactions", params={"limit": 1})
    assert [item["id"] for item in page.json()] == [third_id]
    fetched = client.get(f"/transactions/{second_id}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == second_id
    assert client.get(f"/transactions/{other_transaction_id}").status_code == 404
    assert (
        client.patch(
            "/transactions/999",
            json={"category_id": food.id},
        ).status_code
        == 404
    )


def test_users_cannot_read_or_change_each_others_accounts_and_transactions(
    auth_client: TestClient,
    user_b_headers: dict[str, str],
):
    client = auth_client
    account_response = client.post(
        "/accounts",
        json={"name": "Checking", "bank_name": "Example Bank"},
    )
    assert account_response.status_code == 201
    account = account_response.json()
    transaction_response = client.post(
        f"/accounts/{account['id']}/transactions",
        json={
            "booked_date": "2026-12-07",
            "amount_paise": -1250,
            "description_raw": "Coffee",
        },
    )
    assert transaction_response.status_code == 201
    transaction_id = transaction_response.json()["id"]

    user_a_authorization = client.headers["Authorization"]
    client.headers.update(user_b_headers)

    assert client.get(f"/accounts/{account['id']}").status_code == 404
    assert client.delete(f"/accounts/{account['id']}").status_code == 404
    assert client.get(f"/transactions/{transaction_id}").status_code == 404
    assert (
        client.patch(
            f"/transactions/{transaction_id}",
            json={"category_id": None},
        ).status_code
        == 404
    )
    listed_accounts = client.get("/accounts")
    assert listed_accounts.status_code == 200
    assert account["id"] not in [item["id"] for item in listed_accounts.json()]

    client.headers.update({"Authorization": user_a_authorization})
    account_after_attempts = client.get(f"/accounts/{account['id']}")
    assert account_after_attempts.status_code == 200
    assert account_after_attempts.json() == account
