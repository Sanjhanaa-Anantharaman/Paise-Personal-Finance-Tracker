import re
from collections import defaultdict
from datetime import date
from itertools import pairwise
from statistics import mean, median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ml.preprocessing import preprocess_text
from app.models.account import AccountModel
from app.models.transaction import TransactionModel
from app.schemas.analytics import RecurringPaymentRead, RecurringTransactionRead

FREQUENCIES = (
    ("weekly", 7.0),
    ("monthly", 365.2425 / 12),
    ("yearly", 365.2425),
)
REGULARITY_TOLERANCE = 0.20
AMOUNT_TOLERANCE = 0.10
MIN_OCCURRENCES = 3
NON_WORD_RE = re.compile(r"[^\w]+", re.UNICODE)
WHITESPACE_RE = re.compile(r"\s+")


def _normalize_merchant(merchant: str | None, particulars: str) -> str:
    source = merchant or particulars
    normalized = NON_WORD_RE.sub(" ", preprocess_text(source))
    return WHITESPACE_RE.sub(" ", normalized).strip().upper()


def _frequency_for_dates(dates: list[date]) -> str | None:
    gaps = [(right - left).days for left, right in pairwise(dates)]
    if not gaps:
        return None

    matches = []
    for frequency, expected_days in FREQUENCIES:
        deviations = [abs(gap - expected_days) for gap in gaps]
        if all(
            deviation <= expected_days * REGULARITY_TOLERANCE
            for deviation in deviations
        ):
            matches.append((sum(deviations) / expected_days, frequency))
    return min(matches)[1] if matches else None


def list_for_user(db: Session, user_id: int) -> list[RecurringPaymentRead]:
    stmt = (
        select(
            TransactionModel.booked_date,
            TransactionModel.amount_paise,
            TransactionModel.description_raw,
            TransactionModel.merchant_clean,
        )
        .join(AccountModel, TransactionModel.account_id == AccountModel.id)
        .where(
            AccountModel.user_id == user_id,
            TransactionModel.amount_paise < 0,
        )
        .order_by(TransactionModel.booked_date, TransactionModel.id)
    )
    groups = defaultdict(list)
    for row in db.execute(stmt):
        merchant = _normalize_merchant(row.merchant_clean, row.description_raw)
        if merchant:
            groups[merchant].append(row)

    payments = []
    for merchant, rows in sorted(groups.items()):
        if len(rows) < MIN_OCCURRENCES:
            continue

        dates = [row.booked_date for row in rows]
        frequency = _frequency_for_dates(dates)
        amounts = [abs(row.amount_paise) for row in rows]
        median_amount = median(amounts)
        amounts_are_similar = all(
            abs(amount - median_amount) <= median_amount * AMOUNT_TOLERANCE
            for amount in amounts
        )
        payments.append(
            RecurringPaymentRead(
                merchant=merchant,
                frequency=frequency,
                average_amount=round(mean(amounts)),
                occurrences=len(rows),
                likely_recurring=frequency is not None and amounts_are_similar,
                transactions=[
                    RecurringTransactionRead(
                        booked_date=row.booked_date,
                        amount_paise=row.amount_paise,
                        particulars=row.description_raw,
                    )
                    for row in rows
                ],
            )
        )
    return payments
