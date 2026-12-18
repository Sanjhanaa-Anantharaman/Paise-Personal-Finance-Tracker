from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user_id
from app.db.base import get_db
from app.schemas.budget import BudgetRead, BudgetStatusRead, BudgetUpsert
from app.services import budgets

router = APIRouter(prefix="/budgets", tags=["budgets"])


@router.put("", response_model=BudgetRead)
def put_budget(
    data: BudgetUpsert,
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> BudgetRead:
    return budgets.upsert(db, user_id, data)


@router.get("", response_model=list[BudgetStatusRead])
def get_budgets(
    year: Annotated[int, Query(ge=1, le=9999)],
    month: Annotated[int, Query(ge=1, le=12)],
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> list[BudgetStatusRead]:
    return budgets.list_for_month(db, user_id, year, month)
