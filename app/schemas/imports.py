from pydantic import BaseModel


class ImportResult(BaseModel):
    rows_total: int
    rows_added: int
    rows_skipped: int
