from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user_id
from app.db.base import get_db
from app.models.category import CategoryModel
from app.schemas.category import CategoryCreate, CategoryRead

router = APIRouter(prefix="/categories", tags=["categories"])

DEFAULT_CATEGORIES = (
    "Education",
    "Entertainment",
    "Financial Charges",
    "Food",
    "Food & Dining",
    "Groceries",
    "Healthcare",
    "Housing & Utilities",
    "Income",
    "Other",
    "Shopping",
    "Transfers",
    "Transport",
)


@router.get("", response_model=list[CategoryRead])
def list_categories(
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> list[CategoryModel]:
    existing = list(
        db.scalars(
            select(CategoryModel)
            .where(CategoryModel.user_id == user_id)
            .order_by(func.lower(CategoryModel.name))
        ).all()
    )
    if existing:
        return existing

    seeded = [
        CategoryModel(user_id=user_id, name=name) for name in DEFAULT_CATEGORIES
    ]
    db.add_all(seeded)
    db.commit()
    for category in seeded:
        db.refresh(category)
    return seeded


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(
    data: CategoryCreate,
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> CategoryModel:
    existing = db.scalar(
        select(CategoryModel).where(
            CategoryModel.user_id == user_id,
            func.lower(CategoryModel.name) == data.name.lower(),
        )
    )
    if existing is not None:
        return existing

    category = CategoryModel(user_id=user_id, name=data.name)
    db.add(category)
    db.commit()
    db.refresh(category)
    return category
