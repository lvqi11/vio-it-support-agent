import os

from fastapi import HTTPException

from app.config import get_settings
from app.security import require_scope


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


def test_scoped_service_token_allows_matching_scope() -> None:
    _reset_settings(OPS_READ_TOKEN="ops-token")
    dependency = require_scope("ops:read")
    dependency(x_service_token="ops-token")


def test_admin_token_is_superuser_fallback() -> None:
    _reset_settings(ADMIN_TOKEN="admin-token", OPS_READ_TOKEN="ops-token")
    dependency = require_scope("ops:read")
    dependency(x_admin_token="admin-token")


def test_wrong_service_token_is_rejected() -> None:
    _reset_settings(OPS_READ_TOKEN="ops-token")
    dependency = require_scope("ops:read")
    try:
        dependency(x_service_token="wrong-token")
    except HTTPException as exc:
        assert exc.status_code == 403
    else:
        raise AssertionError("Wrong service token should be rejected.")
