import logging
from datetime import timedelta

from fastapi.testclient import TestClient

from app.core.login_rate_limit import LoginAttemptLimiter
from app.core.security import create_access_token
from app.services import users


def test_register_returns_safe_user_and_conflicts_on_duplicate(client: TestClient):
    payload = {"email": "new@example.com", "password": "secure-password"}

    response = client.post("/auth/register", json=payload)

    assert response.status_code == 201
    assert response.json()["email"] == payload["email"]
    assert "password" not in response.json()
    assert "password_hashed" not in response.json()
    assert client.post("/auth/register", json=payload).status_code == 409
    assert (
        client.post(
            "/auth/register",
            json={"email": "short-password@example.com", "password": "short"},
        ).status_code
        == 400
    )


def test_login_uses_email_username_and_uniform_failure(client: TestClient):
    credentials = {"email": "login@example.com", "password": "secure-password"}
    assert client.post("/auth/register", json=credentials).status_code == 201

    valid_login = client.post(
        "/auth/login",
        data={"username": credentials["email"], "password": credentials["password"]},
    )
    assert valid_login.status_code == 200
    assert valid_login.json()["token_type"] == "bearer"
    assert valid_login.json()["access_token"]

    wrong_password = client.post(
        "/auth/login",
        data={"username": credentials["email"], "password": "wrong-password"},
    )
    unknown_email = client.post(
        "/auth/login",
        data={"username": "unknown@example.com", "password": "wrong-password"},
    )
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()


def test_unknown_email_checks_dummy_password_hash(client: TestClient, monkeypatch):
    verified_hashes = []
    real_verify_password = users.verify_password

    def track_verification(password: str, hashed_password: str) -> bool:
        verified_hashes.append(hashed_password)
        return real_verify_password(password, hashed_password)

    monkeypatch.setattr(users, "verify_password", track_verification)

    response = client.post(
        "/auth/login",
        data={"username": "unknown@example.com", "password": "not-the-password"},
    )

    assert response.status_code == 401
    assert verified_hashes == [users.DUMMY_PASSWORD_HASH]


def test_failed_login_is_logged_without_credentials(client: TestClient, caplog):
    username = "private-user@example.com"
    password = "private-password"
    with caplog.at_level(logging.WARNING, logger="finance_tracker"):
        response = client.post(
            "/auth/login",
            data={"username": username, "password": password},
        )

    assert response.status_code == 401
    assert any(record.event == "auth.login.failed" for record in caplog.records)
    assert username not in caplog.text
    assert password not in caplog.text


def test_protected_route_rejects_missing_invalid_and_expired_tokens(
    client: TestClient,
):
    missing_token = client.get("/accounts")
    assert missing_token.status_code == 401
    assert missing_token.json()["success"] is False
    assert missing_token.json()["error"]["code"] == "UNAUTHENTICATED"
    assert missing_token.headers["www-authenticate"] == "Bearer"

    client.headers["Authorization"] = "Bearer invalid-token"
    invalid_token = client.get("/accounts")
    assert invalid_token.status_code == 401
    assert invalid_token.json()["error"]["code"] == "UNAUTHENTICATED"

    client.headers["Authorization"] = "Bearer " + create_access_token(
        {"sub": "1"},
        expires_delta=timedelta(seconds=-1),
    )
    expired_token = client.get("/accounts")
    assert expired_token.status_code == 401
    assert expired_token.json()["error"]["code"] == "UNAUTHENTICATED"


def test_login_rate_limit_is_per_username(client: TestClient):
    user_a = {"email": "limited@example.com", "password": "secure-password"}
    user_b = {"email": "other@example.com", "password": "secure-password"}
    assert client.post("/auth/register", json=user_a).status_code == 201
    assert client.post("/auth/register", json=user_b).status_code == 201

    for _ in range(5):
        response = client.post(
            "/auth/login",
            data={"username": user_a["email"], "password": "wrong-password"},
        )
        assert response.status_code == 401

    blocked = client.post(
        "/auth/login",
        data={"username": user_a["email"], "password": user_a["password"]},
    )
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "TOO_MANY_REQUESTS"

    other_user_login = client.post(
        "/auth/login",
        data={"username": user_b["email"], "password": user_b["password"]},
    )
    assert other_user_login.status_code == 200


def test_login_rate_limit_expires_after_window():
    now = [0.0]
    limiter = LoginAttemptLimiter(clock=lambda: now[0])

    for _ in range(5):
        assert limiter.begin_attempt("user@example.com")
        limiter.finish_attempt("user@example.com", succeeded=False)
    assert not limiter.begin_attempt("user@example.com")

    now[0] += 15 * 60
    assert limiter.begin_attempt("user@example.com")
    limiter.finish_attempt("user@example.com", succeeded=None)
