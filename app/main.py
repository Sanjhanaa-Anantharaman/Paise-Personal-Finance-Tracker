from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from joblib import load
from sklearn.pipeline import Pipeline
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.accounts import router as accounts_router
from app.api.analytics import router as analytics_router
from app.api.auth import router as auth_router
from app.api.budgets import router as budgets_router
from app.api.categories import router as categories_router
from app.api.imports import router as imports_router
from app.api.transactions import router as transactions_router
from app.core.config import settings
from app.db.base import get_db
from app.utils.errors import (
    http_exception_handler,
    unhandled_exception_handler,
    upload_validation_exception_handler,
    validation_exception_handler,
)
from app.utils.file_validation import UploadValidationError
from app.utils.logger import configure_logging

configure_logging()

MODEL_PATH = Path(__file__).parent / "ml" / "artifacts" / "transaction_model.joblib"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    model = load(MODEL_PATH)
    if not isinstance(model, Pipeline) or not all(
        callable(getattr(model, method, None))
        for method in ("predict", "predict_proba")
    ):
        raise TypeError(f"Model at {MODEL_PATH} is not a usable classifier pipeline")

    app.state.transaction_model = model
    try:
        yield
    finally:
        app.state.transaction_model = None


app = FastAPI(lifespan=lifespan)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(UploadValidationError, upload_validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)
app.include_router(accounts_router)
app.include_router(analytics_router)
app.include_router(budgets_router)
app.include_router(categories_router)
app.include_router(imports_router)
app.include_router(transactions_router)


@app.get("/health")
def health(db: Annotated[Session, Depends(get_db)]):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
