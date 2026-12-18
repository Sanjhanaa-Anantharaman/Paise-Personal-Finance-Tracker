from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class MonthlyCategorySpending(BaseModel):
    category: str
    amount: int = Field(description="Withdrawal amount in paise.")
    transaction_count: int


class MonthlySpendingRead(BaseModel):
    year: int
    month: int
    total_spending: int = Field(description="Total withdrawal amount in paise.")
    categories: list[MonthlyCategorySpending]


class RecurringTransactionRead(BaseModel):
    booked_date: date
    amount_paise: int = Field(description="Signed transaction amount in paise.")
    particulars: str


class RecurringPaymentRead(BaseModel):
    merchant: str
    frequency: Literal["weekly", "monthly", "yearly"] | None
    average_amount: int = Field(description="Average withdrawal amount in paise.")
    occurrences: int
    likely_recurring: bool
    transactions: list[RecurringTransactionRead]
