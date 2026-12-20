from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.utils.errors import unhandled_exception_handler


def test_unhandled_errors_use_generic_envelope():
    test_app = FastAPI()
    test_app.add_exception_handler(Exception, unhandled_exception_handler)

    @test_app.get("/failure")
    def fail():
        raise RuntimeError("database password and internal path")

    with TestClient(test_app, raise_server_exceptions=False) as client:
        response = client.get("/failure")

    assert response.status_code == 500
    assert response.json() == {
        "success": False,
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected error occurred.",
        },
    }
    assert "database password" not in response.text
    assert "internal path" not in response.text
