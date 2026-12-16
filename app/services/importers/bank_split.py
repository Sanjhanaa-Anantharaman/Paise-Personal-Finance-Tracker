import io

import pandas as pd
from pandas.errors import EmptyDataError

from app.services.importers.base import (
    BANK_SPLIT_DATE_FORMAT,
    BANK_SPLIT_REQUIRED_HEADERS,
    ImportParseError,
    ParsedRow,
    RowError,
)
from app.services.importers.common import (
    extract_merchant,
    parse_date,
    split_particulars,
    to_paise,
)


def parse(content: bytes) -> list[ParsedRow]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")

    try:
        dataframe = pd.read_csv(
            io.StringIO(text),
            dtype=str,
            keep_default_na=False,
            skipinitialspace=True,
        )
    except EmptyDataError as exc:
        raise ImportParseError("empty", []) from exc

    dataframe.columns = [str(column).strip().lower() for column in dataframe.columns]
    if "withdrawal" in dataframe.columns and "withdrawals" not in dataframe.columns:
        dataframe = dataframe.rename(columns={"withdrawal": "withdrawals"})
    missing_headers = BANK_SPLIT_REQUIRED_HEADERS - set(dataframe.columns)
    if missing_headers:
        missing = ", ".join(sorted(missing_headers))
        raise ImportParseError(f"Missing required headers: {missing}", [])
    if dataframe.empty:
        raise ImportParseError("empty", [])

    parsed_rows = []
    errors = []
    for row_number, (_, row) in enumerate(dataframe.iterrows(), start=1):
        if all(not str(value).strip() for value in row):
            continue

        try:
            description_raw, reference = split_particulars(row["particulars"])
            parsed_rows.append(
                ParsedRow(
                    booked_date=parse_date(row["date"], BANK_SPLIT_DATE_FORMAT),
                    amount_paise=to_paise(row["deposit"])
                    - to_paise(row["withdrawals"]),
                    description_raw=description_raw,
                    balance_paise=to_paise(row["balance"]),
                    reference=reference,
                    merchant_clean=extract_merchant(description_raw),
                )
            )
        except ValueError as exc:
            errors.append(RowError(row=row_number, message=str(exc)))
            if len(errors) == 10:
                break

    if errors:
        details = "; ".join(f"row {error.row}: {error.message}" for error in errors)
        raise ImportParseError(
            f"Failed to parse bank split CSV: {details}",
            errors,
        )
    if not parsed_rows:
        raise ImportParseError("empty", [])

    return parsed_rows
