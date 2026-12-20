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
    with TestClient(app, base_url="https://testserver") as test_client:
        csrf = test_client.get("/auth/csrf")
        assert csrf.status_code == 200
        test_client.headers["X-CSRF-Token"] = csrf.json()["csrf_token"]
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
    access_token = login.cookies.get("access_token")
    csrf_token = client.headers["X-CSRF-Token"]
    assert access_token
    client.headers["Cookie"] = f"access_token={access_token}; csrf_token={csrf_token}"
    client.cookies.clear()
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
    access_token = login.cookies.get("access_token")
    assert access_token
    csrf_token = client.headers["X-CSRF-Token"]
    return {"Cookie": f"access_token={access_token}; csrf_token={csrf_token}"}
