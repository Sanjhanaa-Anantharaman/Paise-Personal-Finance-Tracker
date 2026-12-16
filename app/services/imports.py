import hashlib
from collections import Counter

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.transaction import TransactionModel
from app.services.importers.base import ParsedRow


def import_rows(
    db: Session,
    account_id: int,
    rows: list[ParsedRow],
) -> tuple[int, int]:
    seen = Counter()
    fingerprints = []
    for row in rows:
        base = (
            f"{row.booked_date}|{row.amount_paise}|"
            f"{row.description_raw.strip().lower()}|"
            f"{row.balance_paise if row.balance_paise is not None else ''}|"
            f"{row.reference or ''}"
        )
        occurrence = seen[base]
        seen[base] += 1
        dedupe_hash = hashlib.sha256(f"{base}|{occurrence}".encode()).hexdigest()
        fingerprints.append((row, dedupe_hash))

    stmt = select(TransactionModel.dedupe_hash).where(
        TransactionModel.account_id == account_id
    )
    try:
        existing_hashes = set(db.scalars(stmt).all())
        new_transactions = [
            TransactionModel(
                account_id=account_id,
                booked_date=row.booked_date,
                amount_paise=row.amount_paise,
                description_raw=row.description_raw,
                merchant_clean=row.merchant_clean,
                balance_paise=row.balance_paise,
                reference=row.reference,
                dedupe_hash=dedupe_hash,
            )
            for row, dedupe_hash in fingerprints
            if dedupe_hash not in existing_hashes
        ]
        db.add_all(new_transactions)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise

    added = len(new_transactions)
    return added, len(rows) - added
