import csv
import io
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.transaction import TransactionModel

FIXTURES = Path(__file__).parent / "fixtures"
OPENING_BALANCE_PAISE = 25_000_000


def format_paise(paise: int) -> str:
    return f"{paise // 100}.{paise % 100:02d}"


def make_synthetic_csv(row_count: int = 600) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["Date", "Particulars", "Withdrawal", "Deposit", "Balance"])
    balance_paise = OPENING_BALANCE_PAISE

    for index in range(row_count):
        is_deposit = index % 2 == 0
        amount_paise = 12_550 if is_deposit else 5_000
        deposit = format_paise(amount_paise) if is_deposit else ""
        withdrawal = "" if is_deposit else format_paise(amount_paise)
        balance_paise += amount_paise if is_deposit else -amount_paise
        particulars = (
            "NEFT/CR/SAL20261101/ACME TECHNOLOGIES PVT LTD"
            if index == 0
            else f"UPI/TRANSACTION/{index + 1}"
        )
        booked_date = date(2026, 11, 1) + timedelta(days=index // 20)
        writer.writerow(
            [
                booked_date.strftime("%d-%m-%Y"),
                particulars,
                withdrawal,
                deposit,
                format_paise(balance_paise),
            ]
        )

    return output.getvalue().encode("utf-8")


def create_account(client: TestClient) -> int:
    response = client.post(
        "/accounts",
        json={"name": "Checking", "bank_name": "Example Bank"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def upload_csv(client: TestClient, account_id: int, content: bytes):
    return client.post(
        f"/accounts/{account_id}/imports",
        files={"file": ("synthetic.csv", content, "text/csv")},
    )


def count_transactions(db: Session, account_id: int) -> int:
    return db.scalar(
        select(func.count())
        .select_from(TransactionModel)
        .where(TransactionModel.account_id == account_id)
    )


def assert_import_result(
    response,
    rows_total: int,
    rows_added: int,
    rows_skipped: int,
) -> dict:
    payload = response.json()
    assert payload["message"] == "Transactions imported"
    assert payload["rows_total"] == rows_total
    assert payload["rows_added"] == rows_added
    assert payload["rows_skipped"] == rows_skipped
    assert len(payload["transactions"]) == rows_added
    return payload


def test_imports_synthetic_600_row_csv(auth_client: TestClient, db: Session):
    account_id = create_account(auth_client)

    response = upload_csv(auth_client, account_id, make_synthetic_csv())

    assert response.status_code == 200
    assert_import_result(response, 600, 600, 0)
    assert count_transactions(db, account_id) == 600


def test_import_parses_dates_and_converts_deposits_and_withdrawals(
    auth_client: TestClient,
    db: Session,
):
    account_id = create_account(auth_client)
    response = upload_csv(auth_client, account_id, make_synthetic_csv(2))
    assert response.status_code == 200

    transactions = db.scalars(
        select(TransactionModel)
        .where(TransactionModel.account_id == account_id)
        .order_by(TransactionModel.id)
    ).all()

    assert transactions[0].booked_date == date(2026, 11, 1)
    assert transactions[0].amount_paise == 12_550
    assert transactions[1].booked_date == date(2026, 11, 1)
    assert transactions[1].amount_paise == -5_000


def test_import_preserves_particulars_and_stores_balance_separately(
    auth_client: TestClient,
    db: Session,
):
    account_id = create_account(auth_client)
    response = upload_csv(auth_client, account_id, make_synthetic_csv(1))
    assert response.status_code == 200

    transaction = db.scalar(
        select(TransactionModel).where(TransactionModel.account_id == account_id)
    )
    assert transaction is not None
    assert transaction.description_raw == (
        "NEFT/CR/SAL20261101/ACME TECHNOLOGIES PVT LTD"
    )
    assert transaction.balance_paise == 25_012_550
    assert transaction.balance_paise != transaction.amount_paise


def test_noisy_particulars_keep_raw_text_and_store_clean_merchant_separately(
    auth_client: TestClient,
    db: Session,
):
    account_id = create_account(auth_client)
    particulars = (
        "UPI/DR/618492017432/UDEMY INDIA / COURSERA/"
        "udemy@ybl/ICIC0000123/419283746501"
    )
    content = (
        b"Date,Particulars,Withdrawal,Deposit,Balance\n"
        + f'02-11-2026,"{particulars}",250.50,,249749.50\n'.encode()
    )

    response = upload_csv(auth_client, account_id, content)

    assert response.status_code == 200
    transaction = db.scalar(
        select(TransactionModel).where(TransactionModel.account_id == account_id)
    )
    assert transaction is not None
    assert transaction.description_raw == particulars
    assert transaction.merchant_clean == "UDEMY INDIA / COURSERA"


def test_invalid_rows_are_rejected(auth_client: TestClient):
    account_id = create_account(auth_client)
    content = (FIXTURES / "bad_date.csv").read_bytes()

    response = upload_csv(auth_client, account_id, content)

    assert response.status_code == 422
    assert response.json()["detail"]["errors"][0]["row"] == 2


def test_reupload_prevents_duplicate_transactions(
    auth_client: TestClient,
    db: Session,
):
    account_id = create_account(auth_client)
    content = make_synthetic_csv()

    first = upload_csv(auth_client, account_id, content)
    assert first.status_code == 200
    assert count_transactions(db, account_id) == 600

    second = upload_csv(auth_client, account_id, content)

    assert second.status_code == 200
    assert_import_result(second, 600, 0, 600)
    assert count_transactions(db, account_id) == 600


def test_invalid_import_does_not_partially_save_transactions(
    auth_client: TestClient,
    db: Session,
):
    account_id = create_account(auth_client)
    content = (
        b"Date,Particulars,Withdrawal,Deposit,Balance\n"
        b"01-11-2026,Valid row,,10.00,250010.00\n"
        b"32-11-2026,Invalid row,5.00,,250005.00\n"
    )

    response = upload_csv(auth_client, account_id, content)

    assert response.status_code == 422
    assert response.json()["detail"]["errors"][0]["row"] == 2
    assert count_transactions(db, account_id) == 0
