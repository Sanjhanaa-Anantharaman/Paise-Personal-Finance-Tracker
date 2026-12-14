import io
from collections.abc import Callable

import pandas as pd
from pandas.errors import EmptyDataError

from app.services.importers.bank_split import parse as parse_bank_split
from app.services.importers.base import (
    BANK_SPLIT_REQUIRED_HEADERS,
    ImportParseError,
    ParsedRow,
)

Importer = Callable[[bytes], list[ParsedRow]]

PARSERS: dict[str, Importer] = {
    "bank_split": parse_bank_split,
}


def get_parser(source: str) -> Importer:
    try:
        return PARSERS[source]
    except KeyError as exc:
        raise ValueError(f"Unknown import source: {source}") from exc


def parse(content: bytes) -> list[ParsedRow]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")

    try:
        columns = pd.read_csv(
            io.StringIO(text),
            dtype=str,
            keep_default_na=False,
            skipinitialspace=True,
            nrows=0,
        ).columns
    except EmptyDataError:
        return get_parser("bank_split")(content)

    found_columns = [str(column).strip().lower() for column in columns]
    if not set(found_columns).intersection(BANK_SPLIT_REQUIRED_HEADERS):
        supported_formats = ", ".join(sorted(PARSERS))
        raise ImportParseError(
            "Unknown CSV format. "
            f"Found columns: {', '.join(found_columns)}. "
            f"Supported formats: {supported_formats}",
            [],
        )

    return get_parser("bank_split")(content)
