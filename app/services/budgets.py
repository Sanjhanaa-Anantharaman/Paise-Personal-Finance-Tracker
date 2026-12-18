from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.budget import BudgetModel
from app.schemas.budget import BudgetStatusRead, BudgetUpsert
from app.services.analytics import monthly_spending


def upsert(
    db: Session,
    user_id: int,
    data: BudgetUpsert,
) -> BudgetModel:
    stmt = select(BudgetModel).where(
        BudgetModel.user_id == user_id,
        func.lower(BudgetModel.category) == data.category.lower(),
    )
    budget = db.scalar(stmt)
    if budget is None:
        budget = BudgetModel(
            user_id=user_id,
            category=data.category,
            monthly_limit=data.monthly_limit,
        )
        db.add(budget)
    else:
        budget.monthly_limit = data.monthly_limit

    try:
        db.commit()
        db.refresh(budget)
    except SQLAlchemyError:
        db.rollback()
        raise
    return budget


def list_for_month(
    db: Session,
    user_id: int,
    year: int,
    month: int,
) -> list[BudgetStatusRead]:
    budgets = db.scalars(
        select(BudgetModel)
        .where(BudgetModel.user_id == user_id)
        .order_by(BudgetModel.category)
    ).all()
    spending = monthly_spending(db, user_id, year, month)
    spent_by_category = {
        category.category.casefold(): category.amount
        for category in spending.categories
    }

    return [
        BudgetStatusRead(
            category=budget.category,
            budget=budget.monthly_limit,
            spent=spent_by_category.get(budget.category.casefold(), 0),
            remaining=budget.monthly_limit
            - spent_by_category.get(budget.category.casefold(), 0),
            overspent=spent_by_category.get(budget.category.casefold(), 0)
            > budget.monthly_limit,
        )
        for budget in budgets
    ]
