from datetime import date, datetime

from sqlalchemy import ForeignKey, Index, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TransactionModel(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        UniqueConstraint(
            "account_id", "dedupe_hash", name="uq_transactions_account_dedupe"
        ),
        Index("ix_transactions_account_date", "account_id", "booked_date"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE")
    )
    booked_date: Mapped[date]
    amount_paise: Mapped[int]
    description_raw: Mapped[str]
    merchant_clean: Mapped[str | None]
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), index=True
    )
    category_source: Mapped[str | None]
    balance_paise: Mapped[int | None]
    dedupe_hash: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    reference: Mapped[str | None] = mapped_column(index=True)
