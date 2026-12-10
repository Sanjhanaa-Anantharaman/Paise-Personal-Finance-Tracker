from datetime import timedelta

from fastapi.testclient import TestClient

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
        == 422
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


def test_protected_route_rejects_missing_invalid_and_expired_tokens(
    client: TestClient,
):
    missing_token = client.get("/accounts")
    assert missing_token.status_code == 401
    assert missing_token.json()["detail"] == "Could not validate credentials"
    assert missing_token.headers["www-authenticate"] == "Bearer"

    client.headers["Authorization"] = "Bearer invalid-token"
    invalid_token = client.get("/accounts")
    assert invalid_token.status_code == 401
    assert invalid_token.json()["detail"] == "Could not validate credentials"

    client.headers["Authorization"] = (
        "Bearer "
        + create_access_token(
            {"sub": "1"},
            expires_delta=timedelta(seconds=-1),
        )
    )
    expired_token = client.get("/accounts")
    assert expired_token.status_code == 401
    assert expired_token.json()["detail"] == "Could not validate credentials"
