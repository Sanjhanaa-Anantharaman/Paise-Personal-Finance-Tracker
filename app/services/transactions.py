import hashlib
from datetime import date

from sklearn.pipeline import Pipeline
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ml.predictor import predict_category
from app.models.account import AccountModel
from app.models.category import CategoryModel
from app.models.transaction import TransactionModel
from app.schemas.transaction import TransactionCreate
from app.services import accounts
from app.services.importers.common import extract_merchant


def create(
    db: Session,
    user_id: int,
    account_id: int,
    data: TransactionCreate,
    model: Pipeline,
) -> TransactionModel | None:
    if accounts.get(db, user_id, account_id) is None:
        return None

    transaction = _build_transaction(account_id, data, model)
    db.add(transaction)
    try:
        db.commit()
        db.refresh(transaction)
    except SQLAlchemyError:
        db.rollback()
        raise
    return transaction


def create_many(
    db: Session,
    user_id: int,
    account_id: int,
    rows: list[TransactionCreate],
    model: Pipeline,
) -> list[TransactionModel] | None:
    if accounts.get(db, user_id, account_id) is None:
        return None

    transactions = [_build_transaction(account_id, row, model) for row in rows]
    db.add_all(transactions)
    try:
        db.commit()
        for transaction in transactions:
            db.refresh(transaction)
    except SQLAlchemyError:
        db.rollback()
        raise
    return transactions


def _build_transaction(
    account_id: int,
    data: TransactionCreate,
    model: Pipeline,
) -> TransactionModel:
    prediction = predict_category(model, data.description_raw)
    dedupe_hash = hashlib.sha256(
        f"{data.booked_date}|{data.amount_paise}|{data.description_raw}".encode()
    ).hexdigest()
    return TransactionModel(
        account_id=account_id,
        booked_date=data.booked_date,
        amount_paise=data.amount_paise,
        description_raw=data.description_raw,
        merchant_clean=extract_merchant(data.description_raw),
        predicted_category=prediction["predicted_category"],
        corrected_category=None,
        confidence=prediction["confidence"],
        needs_review=prediction["needs_review"],
        category_source=prediction["source"],
        dedupe_hash=dedupe_hash,
    )


def get(
    db: Session,
    user_id: int,
    transaction_id: int,
) -> TransactionModel | None:
    stmt = (
        select(TransactionModel)
        .join(AccountModel, TransactionModel.account_id == AccountModel.id)
        .where(
            TransactionModel.id == transaction_id,
            AccountModel.user_id == user_id,
        )
    )
    return db.scalar(stmt)


def list_for_user(
    db: Session,
    user_id: int,
    date_from: date | None,
    date_to: date | None,
    category_id: int | None,
    limit: int,
    offset: int,
) -> list[TransactionModel]:
    stmt = (
        select(TransactionModel)
        .join(AccountModel, TransactionModel.account_id == AccountModel.id)
        .where(AccountModel.user_id == user_id)
    )
    if date_from:
        stmt = stmt.where(TransactionModel.booked_date >= date_from)
    if date_to:
        stmt = stmt.where(TransactionModel.booked_date <= date_to)
    if category_id:
        stmt = stmt.where(TransactionModel.category_id == category_id)
    stmt = stmt.order_by(
        TransactionModel.booked_date.desc(),
        TransactionModel.id.desc(),
    )
    stmt = stmt.limit(limit).offset(offset)
    return list(db.scalars(stmt).all())


def set_category(
    db: Session,
    user_id: int,
    transaction_id: int,
    category_id: int | None,
) -> TransactionModel | None:
    transaction = get(db, user_id, transaction_id)
    if transaction is None:
        return None

    if category_id is not None:
        category = db.scalar(
            select(CategoryModel).where(
                CategoryModel.id == category_id,
                CategoryModel.user_id == user_id,
            )
        )
        if category is None:
            return None
        transaction.corrected_category = category.name
        transaction.needs_review = False
    else:
        transaction.corrected_category = None

    transaction.category_id = category_id
    transaction.category_source = "user"
    db.commit()
    db.refresh(transaction)
    return transaction
