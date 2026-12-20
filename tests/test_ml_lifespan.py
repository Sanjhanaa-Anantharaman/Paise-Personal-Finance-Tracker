import importlib
from pathlib import Path

import joblib
import pytest
from fastapi.testclient import TestClient
from sklearn.pipeline import Pipeline
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db.base import Base, get_db
from app.models.category import CategoryModel
from app.models.user import UserModel

main_module = importlib.import_module("app.main")


def test_lifespan_loads_model_once_and_clears_state_on_shutdown():
    with TestClient(main_module.app, base_url="https://testserver"):
        model = main_module.app.state.transaction_model
        assert isinstance(model, Pipeline)
        assert callable(model.predict)
        assert callable(model.predict_proba)

    assert main_module.app.state.transaction_model is None


def test_lifespan_fails_startup_when_model_artifact_is_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    monkeypatch.setattr(main_module, "MODEL_PATH", tmp_path / "missing.joblib")

    with (
        pytest.raises(FileNotFoundError),
        TestClient(
            main_module.app,
            base_url="https://testserver",
        ),
    ):
        pytest.fail("Application should not start without its model artifact")


def test_lifespan_fails_startup_for_incompatible_model(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    invalid_model = tmp_path / "invalid.joblib"
    joblib.dump({"not": "a model"}, invalid_model)
    monkeypatch.setattr(main_module, "MODEL_PATH", invalid_model)

    with (
        pytest.raises(TypeError, match="usable classifier pipeline"),
        TestClient(
            main_module.app,
            base_url="https://testserver",
        ),
    ):
        pytest.fail("Application should not start with an incompatible artifact")


def test_model_loads_once_and_correction_survives_restart(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'categorizer.sqlite'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db():
        with test_session() as session:
            yield session

    main_module.app.dependency_overrides[get_db] = override_db
    real_load = main_module.load
    loaded_paths = []

    def tracked_load(path: Path):
        loaded_paths.append(path)
        return real_load(path)

    monkeypatch.setattr(main_module, "load", tracked_load)
    email = "correction-restart@example.com"
    password = "test-password"
    try:
        with TestClient(
            main_module.app,
            base_url="https://testserver",
        ) as client:
            csrf = client.get("/auth/csrf")
            assert csrf.status_code == 200
            client.headers["X-CSRF-Token"] = csrf.json()["csrf_token"]
            registration = client.post(
                "/auth/register",
                json={"email": email, "password": password},
            )
            assert registration.status_code == 201
            login = client.post(
                "/auth/login",
                data={"username": email, "password": password},
            )
            assert login.status_code == 200

            account_response = client.post(
                "/accounts",
                json={"name": "Checking", "bank_name": "Example Bank"},
            )
            assert account_response.status_code == 201
            account_id = account_response.json()["id"]

            with test_session() as session:
                user = session.scalar(select(UserModel).where(UserModel.email == email))
                assert user is not None
                food = CategoryModel(user_id=user.id, name="Food")
                session.add(food)
                session.commit()
                food_id = food.id

            response = client.post(
                f"/accounts/{account_id}/transactions/batch",
                json={
                    "transactions": [
                        {
                            "booked_date": "2026-12-10",
                            "amount_paise": -1200,
                            "particulars": "UPI SWIGGY ORDER",
                        },
                        {
                            "booked_date": "2026-12-11",
                            "amount_paise": -2500,
                            "particulars": "AMAZON PURCHASE",
                        },
                        {
                            "booked_date": "2026-12-12",
                            "amount_paise": -3400,
                            "particulars": "BESCOM ELECTRICITY BILL JUN 2026",
                        },
                    ]
                },
            )
            assert response.status_code == 201
            response_transactions = response.json()["transactions"]
            imported = response_transactions[1]
            transaction_id = imported["id"]
            assert imported["predicted_category"] == "Shopping"
            assert imported["corrected_category"] is None
            assert imported["category"] == "Shopping"
            assert imported["confidence"] is None
            assert imported["needs_review"] is False

            ml_transaction = response_transactions[2]
            assert ml_transaction["predicted_category"] == "Housing & Utilities"
            assert isinstance(ml_transaction["confidence"], float)
            assert ml_transaction["needs_review"] is False

            patch = client.patch(
                f"/transactions/{transaction_id}",
                json={"category_id": food_id},
            )
            assert patch.status_code == 200
            assert patch.json()["predicted_category"] == "Shopping"
            assert patch.json()["corrected_category"] == "Food"
            assert patch.json()["category"] == "Food"

            fetched = client.get(f"/transactions/{transaction_id}")
            assert fetched.status_code == 200
            assert fetched.json()["category"] == "Food"
            assert client.get("/health").status_code == 200
            assert len(loaded_paths) == 1
            assert loaded_paths[0] == main_module.MODEL_PATH

        assert main_module.app.state.transaction_model is None

        with TestClient(
            main_module.app,
            base_url="https://testserver",
        ) as restarted_client:
            csrf = restarted_client.get("/auth/csrf")
            assert csrf.status_code == 200
            restarted_client.headers["X-CSRF-Token"] = csrf.json()["csrf_token"]
            login = restarted_client.post(
                "/auth/login",
                data={"username": email, "password": password},
            )
            assert login.status_code == 200
            fetched = restarted_client.get(f"/transactions/{transaction_id}")
            assert fetched.status_code == 200
            assert fetched.json()["predicted_category"] == "Shopping"
            assert fetched.json()["corrected_category"] == "Food"
            assert fetched.json()["category"] == "Food"
            assert len(loaded_paths) == 2
    finally:
        main_module.app.dependency_overrides.clear()
        engine.dispose()

    assert main_module.app.state.transaction_model is None
