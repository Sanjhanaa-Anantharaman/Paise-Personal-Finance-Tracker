from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user_id
from app.db.base import get_db
from app.schemas.transaction import (
    TransactionCategoryUpdate,
    TransactionCreate,
    TransactionRead,
)
from app.services import transactions

router = APIRouter(tags=["transactions"])


@router.post(
    "/accounts/{account_id}/transactions",
    response_model=TransactionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_transaction(
    account_id: int,
    data: TransactionCreate,
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[int, Depends(get_current_user_id)],
):
    transaction = transactions.create(db, user_id, account_id, data)
    if transaction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found",
        )
    return transaction


@router.get("/transactions", response_model=list[TransactionRead])
def list_transactions(
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[int, Depends(get_current_user_id)],
    date_from: date | None = None,
    date_to: date | None = None,
    category_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    return transactions.list_for_user(
        db,
        user_id,
        date_from,
        date_to,
        category_id,
        limit,
        offset,
    )


@router.get("/transactions/{transaction_id}", response_model=TransactionRead)
def get_transaction(
    transaction_id: int,
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[int, Depends(get_current_user_id)],
):
    transaction = transactions.get(db, user_id, transaction_id)
    if transaction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found",
        )
    return transaction


@router.patch("/transactions/{transaction_id}", response_model=TransactionRead)
def update_transaction_category(
    transaction_id: int,
    data: TransactionCategoryUpdate,
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[int, Depends(get_current_user_id)],
):
    transaction = transactions.set_category(
        db,
        user_id,
        transaction_id,
        data.category_id,
    )
    if transaction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transaction not found",
        )
    return transaction
