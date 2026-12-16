from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class ParsedRow:
    booked_date: date
    amount_paise: int
    description_raw: str
    balance_paise: int | None
    reference: str | None
    merchant_clean: str | None = None


@dataclass(frozen=True)
class RowError:
    row: int
    message: str


class ImportParseError(Exception):
    def __init__(self, message: str, errors: list[RowError]) -> None:
        super().__init__(message)
        self.message = message
        self.errors = errors


ParseRow = Callable[[Mapping[str, str]], ParsedRow]


@dataclass(frozen=True)
class SourceConfig:
    name: str
    required_headers: set[str]
    date_format: str
    parse_row: ParseRow


BANK_SPLIT_REQUIRED_HEADERS = {
    "date",
    "particulars",
    "withdrawals",
    "deposit",
    "balance",
}
BANK_SPLIT_DATE_FORMAT = "%d-%m-%Y"
