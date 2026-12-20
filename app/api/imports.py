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
from pandas.errors import ParserError
from sqlalchemy.orm import Session

from app.core.deps import get_current_user_id
from app.db.base import get_db
from app.schemas.imports import ImportResult
from app.services import accounts, imports
from app.services.importers import registry
from app.services.importers.base import ImportParseError
from app.utils.file_validation import UploadValidationError, read_csv_upload
from app.utils.logger import logger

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

    logger.info(
        "Statement upload started",
        extra={
            "event": "file_upload.started",
            "user_id": user_id,
            "account_id": account_id,
        },
    )

    try:
        content = await read_csv_upload(file)
        rows = registry.parse(content)
    except UploadValidationError as exc:
        logger.warning(
            "Statement upload rejected",
            extra={
                "event": "file_upload.rejected",
                "user_id": user_id,
                "account_id": account_id,
                "error_code": exc.code,
            },
        )
        raise
    except ImportParseError as exc:
        if exc.message == "empty":
            error = UploadValidationError(400, "EMPTY_FILE", "CSV file is empty.")
        elif exc.message.startswith("Missing required headers:"):
            error = UploadValidationError(
                400,
                "MISSING_COLUMNS",
                "CSV file is missing required columns.",
            )
        else:
            error = UploadValidationError(
                400,
                "INVALID_CSV",
                "CSV file is invalid. Check its format and required columns.",
            )
        logger.warning(
            "Statement upload rejected",
            extra={
                "event": "file_upload.rejected",
                "user_id": user_id,
                "account_id": account_id,
                "error_code": error.code,
            },
        )
        raise error from exc
    except ParserError as exc:
        error = UploadValidationError(
            400,
            "INVALID_CSV",
            "CSV file is invalid. Check its format and required columns.",
        )
        logger.warning(
            "Statement upload rejected",
            extra={
                "event": "file_upload.rejected",
                "user_id": user_id,
                "account_id": account_id,
                "error_code": error.code,
            },
        )
        raise error from exc

    rows_added, rows_skipped, imported_transactions = imports.import_rows(
        db,
        account_id,
        rows,
        request.app.state.transaction_model,
    )
    logger.info(
        "Statement upload completed",
        extra={
            "event": "file_upload.completed",
            "user_id": user_id,
            "account_id": account_id,
            "rows_total": len(rows),
            "rows_added": rows_added,
            "rows_skipped": rows_skipped,
        },
    )
    return ImportResult(
        rows_total=len(rows),
        rows_added=rows_added,
        rows_skipped=rows_skipped,
        transactions=imported_transactions,
    )
