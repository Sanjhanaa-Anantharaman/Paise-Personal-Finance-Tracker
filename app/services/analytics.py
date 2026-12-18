from calendar import monthrange
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.account import AccountModel
from app.models.transaction import TransactionModel
from app.schemas.analytics import MonthlyCategorySpending, MonthlySpendingRead


def monthly_spending(
    db: Session,
    user_id: int,
    year: int,
    month: int,
) -> MonthlySpendingRead:
    first_day = date(year, month, 1)
    last_day = date(year, month, monthrange(year, month)[1])
    effective_category = func.coalesce(
        TransactionModel.corrected_category,
        TransactionModel.predicted_category,
        "Uncategorized",
    )
    stmt = (
        select(
            effective_category.label("category"),
            func.sum(func.abs(TransactionModel.amount_paise)).label("amount"),
            func.count(TransactionModel.id).label("transaction_count"),
        )
        .join(AccountModel, TransactionModel.account_id == AccountModel.id)
        .where(
            AccountModel.user_id == user_id,
            TransactionModel.booked_date >= first_day,
            TransactionModel.booked_date <= last_day,
            TransactionModel.amount_paise < 0,
        )
        .group_by(effective_category)
        .order_by(effective_category)
    )

    categories = [
        MonthlyCategorySpending(
            category=row.category,
            amount=row.amount,
            transaction_count=row.transaction_count,
        )
        for row in db.execute(stmt)
    ]
    return MonthlySpendingRead(
        year=year,
        month=month,
        total_spending=sum(category.amount for category in categories),
        categories=categories,
    )
