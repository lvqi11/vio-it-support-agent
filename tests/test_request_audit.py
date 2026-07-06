import os

from fastapi.testclient import TestClient

from app.audit import SECURITY_AUDIT_LOG
from app.config import get_settings


def _reset_settings(**values: str) -> None:
    keys = [
        "ADMIN_TOKEN",
        "KNOWLEDGE_READ_TOKEN",
        "KNOWLEDGE_SYNC_TOKEN",
        "OPS_READ_TOKEN",
        "AUDIT_READ_TOKEN",
        "TICKET_CREATE_TOKEN",
    ]
    for key in keys:
        os.environ.pop(key, None)
    os.environ.update(values)
    get_settings.cache_clear()


def test_protected_request_gets_request_id_and_audit_event() -> None:
    _reset_settings(OPS_READ_TOKEN="ops-token")
    SECURITY_AUDIT_LOG.unlink(missing_ok=True)

    from app.main import app

    client = TestClient(app)
    response = client.get(
        "/api/admin/ops/health-summary",
        headers={"X-Service-Token": "ops-token", "X-Request-ID": "dify-test-request"},
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "dify-test-request"

    records = SECURITY_AUDIT_LOG.read_text(encoding="utf-8")
    assert "dify-test-request" in records
    assert "/api/admin/ops/health-summary" in records
    assert "ops-token" not in records
