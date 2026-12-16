import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CHQ_RE = re.compile(r"(?im)^\s*chq\s*:\s*(\d+)\s*$")
IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$", re.IGNORECASE)
REFERENCE_RE = re.compile(r"^\d{8,}$")
CHARGE_PERIOD_RE = re.compile(
    r"\s+(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)"
    r"[-/](?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)"
    r"\s+\d{4}\b.*$",
    re.IGNORECASE,
)
GST_TRAILER_RE = re.compile(r"\s+\+\s*GST\b.*$", re.IGNORECASE)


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


def extract_merchant(text: str) -> str | None:
    parts = [part.strip() for part in text.split("/")]
    prefix = re.split(r"[/\-]", text, maxsplit=1)[0].strip().upper()

    if prefix == "UPI":
        merchant_start = 3 if len(parts) > 1 and parts[1].upper() in {"DR", "CR"} else 2
        merchant_parts = []
        for part in parts[merchant_start:]:
            if (
                "@" in part
                or IFSC_RE.fullmatch(part)
                or REFERENCE_RE.fullmatch(part)
            ):
                break
            merchant_parts.append(part)
        candidate = " / ".join(merchant_parts)
    elif prefix in {"BBPS", "IMPS", "POS", "ATM"} and len(parts) > 3:
        candidate = parts[3]
    elif prefix in {"SI", "NACH"} and len(parts) > 2:
        candidate = parts[2]
    elif prefix == "CHG" and len(parts) > 2:
        candidate = parts[2]
        candidate = CHARGE_PERIOD_RE.sub("", candidate)
        candidate = GST_TRAILER_RE.sub("", candidate)
    elif prefix == "NEFT" and len(parts) > 3:
        candidate = parts[3]
    elif prefix == "NEFT":
        hyphen_parts = [part.strip() for part in text.split("-")]
        candidate = hyphen_parts[2] if len(hyphen_parts) > 2 else ""
    else:
        return None

    cleaned = candidate.strip(" /-\t")
    return cleaned or None
