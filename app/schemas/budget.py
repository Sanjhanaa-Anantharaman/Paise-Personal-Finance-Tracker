from pydantic import BaseModel, ConfigDict, Field, field_validator


class BudgetUpsert(BaseModel):
    category: str = Field(min_length=1, max_length=100)
    monthly_limit: int = Field(
        ge=0,
        description="Monthly budget limit in paise.",
    )

    @field_validator("category", mode="before")
    @classmethod
    def strip_category(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class BudgetRead(BaseModel):
    id: int
    category: str
    monthly_limit: int = Field(description="Monthly budget limit in paise.")

    model_config = ConfigDict(from_attributes=True)


class BudgetStatusRead(BaseModel):
    category: str
    budget: int = Field(description="Monthly budget limit in paise.")
    spent: int = Field(description="Monthly withdrawal amount in paise.")
    remaining: int = Field(description="Budget remaining in paise.")
    overspent: bool
