import logging
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.transaction import TransactionModel
from app.services.importers.base import ParsedRow
from app.services.importers.common import (
    extract_merchant,
    parse_date,
    split_particulars,
    to_paise,
)
from app.services.importers.registry import parse as parse_csv

FIXTURES = Path(__file__).parent / "fixtures"


def create_account(client: TestClient, headers: dict[str, str] | None = None) -> int:
    response = client.post(
        "/accounts",
        json={"name": "Checking", "bank_name": "Example Bank"},
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()["id"]


def upload_fixture(
    client: TestClient,
    account_id: int,
    fixture_name: str,
    headers: dict[str, str],
):
    with (FIXTURES / fixture_name).open("rb") as file:
        return client.post(
            f"/accounts/{account_id}/imports",
            files={"file": (fixture_name, file, "text/csv")},
            headers=headers,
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


def test_import_happy_path_and_stored_values(
    auth_client: TestClient,
    db: Session,
):
    account_id = create_account(auth_client)
    auth_headers = dict(auth_client.headers)

    response = upload_fixture(
        auth_client,
        account_id,
        "bank_split.csv",
        auth_headers,
    )

    assert response.status_code == 200
    payload = assert_import_result(response, 11, 11, 0)
    first_response_transaction = payload["transactions"][0]
    assert first_response_transaction["id"]
    assert first_response_transaction["particulars"] == (
        "NEFT/CR/SAL20261101/ACME TECHNOLOGIES PVT LTD"
    )
    assert "predicted_category" in first_response_transaction
    assert "confidence" in first_response_transaction
    assert "needs_review" in first_response_transaction

    stored = db.scalars(
        select(TransactionModel)
        .where(TransactionModel.account_id == account_id)
        .order_by(TransactionModel.booked_date, TransactionModel.id)
    ).all()
    assert len(stored) == 11
    assert stored[0].booked_date == date(2026, 11, 1)
    assert stored[0].amount_paise == 4_500_000
    assert stored[0].balance_paise == 5_700_000
    assert stored[0].reference == "000000101001"
    assert stored[0].description_raw == (
        "NEFT/CR/SAL20261101/ACME TECHNOLOGIES PVT LTD"
    )
    assert stored[0].merchant_clean == "ACME TECHNOLOGIES PVT LTD"
    assert stored[1].amount_paise == -25_050
    assert stored[1].balance_paise == 5_674_950
    assert stored[1].reference == "482915000002"


def test_reupload_skips_every_row_and_does_not_change_transaction_count(
    auth_client: TestClient,
    db: Session,
):
    account_id = create_account(auth_client)
    auth_headers = dict(auth_client.headers)
    upload_fixture(auth_client, account_id, "bank_split.csv", auth_headers)
    original_count = count_transactions(db, account_id)

    response = upload_fixture(
        auth_client,
        account_id,
        "bank_split.csv",
        auth_headers,
    )

    assert response.status_code == 200
    assert_import_result(response, 11, 0, 11)
    assert count_transactions(db, account_id) == original_count == 11


def test_both_identical_occurrence_rows_are_imported(
    auth_client: TestClient,
    db: Session,
):
    account_id = create_account(auth_client)
    response = upload_fixture(
        auth_client,
        account_id,
        "bank_split.csv",
        dict(auth_client.headers),
    )
    assert response.status_code == 200

    occurrences = db.scalars(
        select(TransactionModel).where(
            TransactionModel.account_id == account_id,
            TransactionModel.booked_date == date(2026, 11, 5),
            TransactionModel.description_raw == "ATM/CASH WDL/PUNE KOTHRUD",
        )
    ).all()
    assert len(occurrences) == 2
    assert {row.balance_paise for row in occurrences} == {5_454_950, 5_254_950}


def test_overlap_import_adds_only_new_rows(auth_client: TestClient):
    account_id = create_account(auth_client)
    auth_headers = dict(auth_client.headers)
    original = upload_fixture(
        auth_client,
        account_id,
        "bank_split.csv",
        auth_headers,
    )
    assert original.status_code == 200

    overlap = upload_fixture(
        auth_client,
        account_id,
        "bank_split_overlap.csv",
        auth_headers,
    )

    assert overlap.status_code == 200
    assert_import_result(overlap, 5, 2, 3)


def test_bad_date_reports_row_and_inserts_no_rows(
    auth_client: TestClient,
    db: Session,
):
    account_id = create_account(auth_client)

    response = upload_fixture(
        auth_client,
        account_id,
        "bad_date.csv",
        dict(auth_client.headers),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_CSV"
    assert count_transactions(db, account_id) == 0


def test_missing_column_and_empty_file_return_clear_errors(auth_client: TestClient):
    account_id = create_account(auth_client)
    auth_headers = dict(auth_client.headers)

    missing_column = upload_fixture(
        auth_client,
        account_id,
        "missing_column.csv",
        auth_headers,
    )
    assert missing_column.status_code == 400
    assert missing_column.json()["error"]["code"] == "MISSING_COLUMNS"
    assert "missing required columns" in missing_column.json()["error"]["message"]

    empty = upload_fixture(auth_client, account_id, "empty.csv", auth_headers)
    assert empty.status_code == 400
    assert empty.json()["error"]["code"] == "EMPTY_FILE"


def test_unknown_format_returns_validation_error(auth_client: TestClient):
    account_id = create_account(auth_client)
    content = b"Txn Date,Description,Amount\n02-11-2026,x,10.00\n"

    response = auth_client.post(
        f"/accounts/{account_id}/imports",
        files={"file": ("unknown.csv", content, "text/csv")},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_CSV"


def test_import_accepts_singular_withdrawal_column(auth_client: TestClient):
    account_id = create_account(auth_client)
    content = (
        b"Date,Particulars,Withdrawal,Deposit,Balance\n"
        b'02-11-2026,"UPI/603412345671/FRESH MART\nchq: 000000000123",250.50,,749.50\n'
    )

    assert parse_csv(content) == [
        ParsedRow(
            booked_date=date(2026, 11, 2),
            amount_paise=-25_050,
            description_raw="UPI/603412345671/FRESH MART",
            balance_paise=74_950,
            reference="000000000123",
            merchant_clean="FRESH MART",
        )
    ]

    response = auth_client.post(
        f"/accounts/{account_id}/imports",
        files={"file": ("statement.csv", content, "text/csv")},
    )

    assert response.status_code == 200
    assert_import_result(response, 1, 1, 0)


def test_import_response_includes_rule_prediction_and_effective_category(
    auth_client: TestClient,
):
    account_id = create_account(auth_client)
    content = (
        b"Date,Particulars,Withdrawal,Deposit,Balance\n"
        b"02-11-2026,UPI/DR/618492017432/SWIGGY LIMITED,20.00,,980.00\n"
    )

    response = auth_client.post(
        f"/accounts/{account_id}/imports",
        files={"file": ("swiggy.csv", content, "text/csv")},
    )

    assert response.status_code == 200
    transaction = assert_import_result(response, 1, 1, 0)["transactions"][0]
    assert transaction["particulars"] == "UPI/DR/618492017432/SWIGGY LIMITED"
    assert transaction["predicted_category"] == "Food"
    assert transaction["corrected_category"] is None
    assert transaction["category"] == "Food"
    assert transaction["confidence"] is None
    assert transaction["needs_review"] is False
    assert transaction["category_source"] == "rule"


def test_wrong_extension_returns_415(auth_client: TestClient):
    account_id = create_account(auth_client)

    response = auth_client.post(
        f"/accounts/{account_id}/imports",
        files={"file": ("bank.txt", b"not a csv", "text/plain")},
    )

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_pdf_renamed_as_csv_is_rejected(auth_client: TestClient):
    account_id = create_account(auth_client)

    response = auth_client.post(
        f"/accounts/{account_id}/imports",
        files={"file": ("statement.csv", b"%PDF-1.7\nnot a CSV", "text/csv")},
    )

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_csv_extension_with_non_csv_content_type_is_rejected(
    auth_client: TestClient,
):
    account_id = create_account(auth_client)

    response = auth_client.post(
        f"/accounts/{account_id}/imports",
        files={"file": ("statement.csv", b"Date,Particulars\n", "application/pdf")},
    )

    assert response.status_code == 415
    assert response.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_upload_larger_than_five_mib_is_rejected(auth_client: TestClient):
    account_id = create_account(auth_client)

    response = auth_client.post(
        f"/accounts/{account_id}/imports",
        files={
            "file": (
                "oversized.csv",
                b"x" * (5 * 1024 * 1024 + 1),
                "text/csv",
            )
        },
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_another_users_account_returns_404(
    auth_client: TestClient,
    user_b_headers: dict[str, str],
):
    other_account_id = create_account(auth_client, headers=user_b_headers)

    response = upload_fixture(
        auth_client,
        other_account_id,
        "bank_split.csv",
        dict(auth_client.headers),
    )

    assert response.status_code == 404
    assert response.json()["success"] is False
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_upload_events_are_logged_without_filename(
    auth_client: TestClient,
    caplog,
):
    account_id = create_account(auth_client)
    auth_headers = dict(auth_client.headers)

    with caplog.at_level(logging.INFO, logger="finance_tracker"):
        success = upload_fixture(
            auth_client,
            account_id,
            "bank_split.csv",
            auth_headers,
        )
        rejected = auth_client.post(
            f"/accounts/{account_id}/imports",
            files={
                "file": (
                    "private-bank-statement.pdf",
                    b"%PDF-1.7",
                    "text/csv",
                )
            },
        )

    assert success.status_code == 200
    assert rejected.status_code == 415
    assert {record.event for record in caplog.records if hasattr(record, "event")} >= {
        "file_upload.started",
        "file_upload.completed",
        "file_upload.rejected",
    }
    assert "private-bank-statement.pdf" not in caplog.text


@pytest.mark.parametrize(
    ("text", "expected"),
    [("250.50", 25050), ("0.10", 10), ("", 0)],
)
def test_to_paise_examples(text: str, expected: int):
    assert to_paise(text) == expected


def test_to_paise_rejects_garbage():
    with pytest.raises(ValueError, match="Invalid amount"):
        to_paise("abc")


def test_parse_date_examples():
    assert parse_date("02-11-2026", "%d-%m-%Y") == date(2026, 11, 2)
    with pytest.raises(ValueError):
        parse_date("32-11-2026", "%d-%m-%Y")


def test_split_particulars_example():
    text = "NEFT/CR/SAL20261101/ACME TECHNOLOGIES PVT LTD\nchq: 000000101001"

    assert split_particulars(text) == (
        "NEFT/CR/SAL20261101/ACME TECHNOLOGIES PVT LTD",
        "000000101001",
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            ("UPI/DR/618492017432/SWIGGY LIMITED/swiggy@ybl/ICIC0000123/419283746501"),
            "SWIGGY LIMITED",
        ),
        (
            (
                "UPI/DR/618492017432/UDEMY INDIA / COURSERA/"
                "udemy@ybl/ICIC0000123/419283746501"
            ),
            "UDEMY INDIA / COURSERA",
        ),
        (
            ("NEFT-AXISP00918273645-APEX SYSTEMS INDIA PVT LTD-MONTHLY SALARY JUN"),
            "APEX SYSTEMS INDIA PVT LTD",
        ),
        (
            ("CHG/DR/SMS ALERT CHARGES APR-JUN 2026 + GST 18%/A/C 501001234567"),
            "SMS ALERT CHARGES",
        ),
    ],
)
def test_extract_merchant_from_noisy_particulars(text: str, expected: str):
    assert extract_merchant(text) == expected
