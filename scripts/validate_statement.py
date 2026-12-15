import argparse
import csv
import io
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.importers.base import BANK_SPLIT_DATE_FORMAT
from app.services.importers.common import parse_date, to_paise

OPENING_BALANCE_PAISE = 25_000_000
REQUIRED_HEADERS = {"date", "particulars", "deposit", "balance"}
WITHDRAWAL_HEADERS = ("withdrawal", "withdrawals")


def validate_statement(path: Path) -> list[str]:
    content = path.read_bytes()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        return ["Missing header row."]

    headers = {
        header.strip().lower(): header
        for header in reader.fieldnames
        if header is not None
    }
    withdrawal_header = next(
        (header for header in WITHDRAWAL_HEADERS if header in headers),
        None,
    )
    missing = REQUIRED_HEADERS - headers.keys()
    if withdrawal_header is None:
        missing.add("withdrawal")
    if missing:
        return [f"Missing required columns: {', '.join(sorted(missing))}."]

    errors = []
    previous_date: date | None = None
    previous_balance = OPENING_BALANCE_PAISE
    data_rows = 0

    for row_number, row in enumerate(reader, start=1):
        if all(not str(value or "").strip() for value in row.values()):
            continue
        data_rows += 1

        values = {
            normalized: str(row.get(original) or "").strip()
            for normalized, original in headers.items()
        }
        date_value = None
        try:
            date_value = parse_date(values["date"], BANK_SPLIT_DATE_FORMAT)
        except ValueError as exc:
            errors.append(f"Row {row_number}: invalid date: {exc}")

        if date_value is not None:
            if previous_date is not None and date_value < previous_date:
                errors.append(f"Row {row_number}: date is out of chronological order.")
            previous_date = date_value

        withdrawal_text = values.get(withdrawal_header, "")
        deposit_text = values["deposit"]
        if withdrawal_text and deposit_text:
            errors.append(
                f"Row {row_number}: Withdrawal and Deposit cannot both be populated."
            )

        withdrawal = _parse_amount(withdrawal_text, "Withdrawal", row_number, errors)
        deposit = _parse_amount(deposit_text, "Deposit", row_number, errors)
        if withdrawal is not None and withdrawal < 0:
            errors.append(f"Row {row_number}: Withdrawal must be non-negative.")
        if deposit is not None and deposit < 0:
            errors.append(f"Row {row_number}: Deposit must be non-negative.")

        balance_text = values["balance"]
        if not balance_text:
            errors.append(f"Row {row_number}: Balance is required.")
            balance = None
        else:
            balance = _parse_amount(balance_text, "Balance", row_number, errors)

        if (
            balance is not None
            and withdrawal is not None
            and deposit is not None
        ):
            expected_balance = previous_balance + deposit - withdrawal
            if balance != expected_balance:
                errors.append(
                    f"Row {row_number}: balance is {balance_text}, "
                    f"expected {Decimal(expected_balance) / 100:.2f}."
                )
            previous_balance = balance

    if data_rows == 0:
        errors.append("No data rows found.")
    return errors


def _parse_amount(
    text: str,
    field: str,
    row_number: int,
    errors: list[str],
) -> int | None:
    if not text:
        return 0
    try:
        return to_paise(text)
    except ValueError as exc:
        errors.append(f"Row {row_number}: invalid {field}: {exc}")
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a bank statement CSV.")
    parser.add_argument("statement", type=Path, help="Path to the statement CSV.")
    args = parser.parse_args()

    try:
        errors = validate_statement(args.statement)
    except OSError as exc:
        print(f"Could not read statement: {exc}", file=sys.stderr)
        return 2

    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 1

    print("Statement is valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())