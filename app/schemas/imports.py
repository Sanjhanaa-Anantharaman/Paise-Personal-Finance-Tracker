from pydantic import BaseModel

from app.schemas.transaction import TransactionRead


class ImportResult(BaseModel):
    message: str = "Transactions imported"
    rows_total: int
    rows_added: int
    rows_skipped: int
    transactions: list[TransactionRead]
