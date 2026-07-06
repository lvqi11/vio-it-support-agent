import os

from app.config import get_settings
from app.readiness import build_enterprise_readiness


def _reset_settings(**values: str) -> None:
    keys = [
        "ADMIN_TOKEN",
        "KNOWLEDGE_READ_TOKEN",
        "KNOWLEDGE_SYNC_TOKEN",
        "OPS_READ_TOKEN",
        "AUDIT_READ_TOKEN",
        "TICKET_CREATE_TOKEN",
        "LLM_API_KEY",
        "BOOKSTACK_URL",
        "BOOKSTACK_TOKEN_ID",
        "BOOKSTACK_TOKEN_SECRET",
        "NETDATA_BASE_URL",
    ]
    for key in keys:
        os.environ.pop(key, None)
    os.environ.update(values)
    get_settings.cache_clear()


def test_readiness_reports_presence_without_secret_values() -> None:
    _reset_settings(
        ADMIN_TOKEN="admin-secret",
        KNOWLEDGE_READ_TOKEN="knowledge-read-secret",
        OPS_READ_TOKEN="ops-read-secret",
        AUDIT_READ_TOKEN="audit-read-secret",
        LLM_API_KEY="llm-secret",
        BOOKSTACK_URL="http://bookstack.local",
        BOOKSTACK_TOKEN_ID="bookstack-id-secret",
        BOOKSTACK_TOKEN_SECRET="bookstack-token-secret",
    )

    readiness = build_enterprise_readiness(20)

    assert readiness["tokens_configured"]["admin"] is True
    assert readiness["tokens_configured"]["knowledge_read"] is True
    assert readiness["integrations_configured"]["llm_api"] is True
    assert readiness["integrations_configured"]["bookstack"] is True
    assert readiness["protection"]["ask_rate_limit_enabled"] is True

    serialized = str(readiness)
    assert "admin-secret" not in serialized
    assert "llm-secret" not in serialized
    assert "bookstack-token-secret" not in serialized
