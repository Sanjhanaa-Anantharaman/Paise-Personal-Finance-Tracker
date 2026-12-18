from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user_id
from app.db.base import get_db
from app.schemas.analytics import MonthlySpendingRead, RecurringPaymentRead
from app.services import analytics, recurring

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/monthly-spending", response_model=MonthlySpendingRead)
def get_monthly_spending(
    year: Annotated[int, Query(ge=1, le=9999)],
    month: Annotated[int, Query(ge=1, le=12)],
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> MonthlySpendingRead:
    return analytics.monthly_spending(db, user_id, year, month)


@router.get("/recurring-payments", response_model=list[RecurringPaymentRead])
def get_recurring_payments(
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> list[RecurringPaymentRead]:
    return recurring.list_for_user(db, user_id)
