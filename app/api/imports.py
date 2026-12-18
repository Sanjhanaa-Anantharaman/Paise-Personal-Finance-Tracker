from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.core.deps import get_current_user_id
from app.db.base import get_db
from app.schemas.imports import ImportResult
from app.services import accounts, imports
from app.services.importers import registry
from app.services.importers.base import ImportParseError

MAX_IMPORT_SIZE = 5 * 1024 * 1024

router = APIRouter(prefix="/accounts", tags=["imports"])


@router.post("/{account_id}/imports", response_model=ImportResult)
async def import_account_file(
    account_id: int,
    file: Annotated[UploadFile, File()],
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    user_id: Annotated[int, Depends(get_current_user_id)],
) -> ImportResult:
    if accounts.get(db, user_id, account_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found",
        )

    if file.filename is None or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Upload must be a .csv file",
        )

    content = await file.read(MAX_IMPORT_SIZE + 1)
    if len(content) > MAX_IMPORT_SIZE:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="File must be no larger than 5 MB",
        )

    try:
        rows = registry.parse(content)
    except ImportParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={
                "message": exc.message,
                "errors": [
                    {"row": error.row, "message": error.message} for error in exc.errors
                ],
            },
        ) from exc

    rows_added, rows_skipped, imported_transactions = imports.import_rows(
        db,
        account_id,
        rows,
        request.app.state.transaction_model,
    )
    return ImportResult(
        rows_total=len(rows),
        rows_added=rows_added,
        rows_skipped=rows_skipped,
        transactions=imported_transactions,
    )
