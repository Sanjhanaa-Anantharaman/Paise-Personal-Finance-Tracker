from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.accounts import router as accounts_router
from app.api.auth import router as auth_router
from app.api.imports import router as imports_router
from app.api.transactions import router as transactions_router


@asynccontextmanager
async def lifespan(app):
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(auth_router)
app.include_router(accounts_router)
app.include_router(imports_router)
app.include_router(transactions_router)


@app.get("/health")
def health():
    return {"status": "ok"}
