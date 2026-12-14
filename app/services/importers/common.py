import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CHQ_RE = re.compile(r"(?im)^\s*chq\s*:\s*(\d+)\s*$")


def to_paise(text: str) -> int:
    value = text.strip()
    if not value:
        return 0

    try:
        amount = Decimal(value)
        if not amount.is_finite():
            raise ValueError("Amount must be a finite decimal value")
        return int((amount * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    except InvalidOperation as exc:
        raise ValueError(f"Invalid amount: {text!r}") from exc


def parse_date(text: str, fmt: str) -> date:
    return datetime.strptime(text, fmt).date()


def split_particulars(text: str) -> tuple[str, str | None]:
    lines = text.splitlines()
    reference = None
    description_lines = []

    for line in lines:
        match = CHQ_RE.search(line)
        if match and reference is None:
            reference = match.group(1)
        else:
            cleaned_line = line.strip()
            if cleaned_line:
                description_lines.append(cleaned_line)

    return " ".join(description_lines), reference
