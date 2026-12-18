from datetime import date, datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, computed_field


class TransactionCreate(BaseModel):
    booked_date: date
    amount_paise: int
    description_raw: str = Field(
        validation_alias=AliasChoices("description_raw", "particulars")
    )


class TransactionRead(BaseModel):
    id: int
    account_id: int
    booked_date: date
    amount_paise: int
    description_raw: str
    category: str | None
    predicted_category: str | None
    corrected_category: str | None
    confidence: float | None
    needs_review: bool
    merchant_clean: str | None
    category_id: int | None
    category_source: str | None
    balance_paise: int | None
    dedupe_hash: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @computed_field
    @property
    def particulars(self) -> str:
        return self.description_raw


class TransactionCategoryUpdate(BaseModel):
    category_id: int | None


class TransactionBatchCreate(BaseModel):
    transactions: list[TransactionCreate] = Field(min_length=1)


class TransactionBatchRead(BaseModel):
    message: str = "Transactions imported"
    transactions: list[TransactionRead]
