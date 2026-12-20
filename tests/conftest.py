import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.login_rate_limit import login_attempt_limiter
from app.db.base import Base, get_db
from app.main import app

USER_A = {"email": "user-a@example.com", "password": "secure-password-a"}
USER_B = {"email": "user-b@example.com", "password": "secure-password-b"}


@pytest.fixture(autouse=True)
def reset_login_attempts():
    login_attempt_limiter.reset()
    yield
    login_attempt_limiter.reset()


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture
def client(db):
    def override():
        yield db

    app.dependency_overrides[get_db] = override
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def auth_client(client):
    registration = client.post("/auth/register", json=USER_A)
    assert registration.status_code == 201

    login = client.post(
        "/auth/login",
        data={"username": USER_A["email"], "password": USER_A["password"]},
    )
    assert login.status_code == 200
    client.headers.update({"Authorization": f"Bearer {login.json()['access_token']}"})
    return client


@pytest.fixture
def user_b_headers(client):
    registration = client.post("/auth/register", json=USER_B)
    assert registration.status_code == 201

    login = client.post(
        "/auth/login",
        data={"username": USER_B["email"], "password": USER_B["password"]},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}
