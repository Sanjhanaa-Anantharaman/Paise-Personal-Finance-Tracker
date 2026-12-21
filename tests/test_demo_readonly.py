from app.core.config import settings


def test_demo_account_can_read_but_cannot_write(auth_client, monkeypatch):
    monkeypatch.setattr(settings, "demo_account_email", "USER-A@example.com")

    read_response = auth_client.get("/accounts")
    write_response = auth_client.post(
        "/accounts",
        json={"name": "Changed account", "bank_name": "Sample Bank"},
    )

    assert read_response.status_code == 200
    assert write_response.status_code == 403
    assert write_response.json()["error"]["code"] == "FORBIDDEN"
