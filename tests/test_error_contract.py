from fastapi.testclient import TestClient

from app.main import app


def test_protected_error_uses_uniform_contract() -> None:
    client = TestClient(app)
    response = client.get(
        "/api/admin/ops/health-summary",
        headers={"X-Request-ID": "dify-error-check"},
    )

    assert response.status_code == 403
    assert response.headers["X-Request-ID"] == "dify-error-check"
    payload = response.json()
    assert payload["error"]["code"] == "forbidden"
    assert payload["error"]["request_id"] == "dify-error-check"
    assert "X-Service-Token" not in str(payload)
    assert "X-Admin-Token" not in str(payload)


def test_validation_error_uses_uniform_contract() -> None:
    client = TestClient(app)
    response = client.post(
        "/api/ask",
        json={"question": ""},
        headers={"X-Request-ID": "dify-validation-check"},
    )

    assert response.status_code == 422
    assert response.headers["X-Request-ID"] == "dify-validation-check"
    payload = response.json()
    assert payload["error"]["code"] == "validation_error"
    assert payload["error"]["request_id"] == "dify-validation-check"
    assert payload["error"]["details"]
