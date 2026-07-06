from __future__ import annotations

from typing import Any

from app.config import get_settings


def _configured(value: str) -> bool:
    return bool(value.strip())


def build_enterprise_readiness(knowledge_documents: int) -> dict[str, Any]:
    settings = get_settings()
    tokens = {
        "admin": _configured(settings.admin_token),
        "knowledge_read": _configured(settings.knowledge_read_token),
        "knowledge_sync": _configured(settings.knowledge_sync_token),
        "ops_read": _configured(settings.ops_read_token),
        "audit_read": _configured(settings.audit_read_token),
        "ticket_create": _configured(settings.ticket_create_token),
    }
    integrations = {
        "llm_api": _configured(settings.llm_api_key),
        "bookstack": _configured(settings.bookstack_url)
        and _configured(settings.bookstack_token_id)
        and _configured(settings.bookstack_token_secret),
        "netdata": _configured(settings.netdata_base_url),
    }
    knowledge = {
        "documents": knowledge_documents,
        "ready": knowledge_documents > 0,
    }
    protection = {
        "ask_rate_limit_per_minute": settings.ask_rate_limit_per_minute,
        "ask_rate_limit_enabled": settings.ask_rate_limit_per_minute > 0,
    }

    blocking_items: list[str] = []
    recommendations: list[str] = []
    if not tokens["admin"]:
        blocking_items.append("ADMIN_TOKEN is not configured; protected admin fallback is disabled.")
    if not tokens["knowledge_read"]:
        recommendations.append("Configure KNOWLEDGE_READ_TOKEN before connecting Dify knowledge dashboard tools.")
    if not tokens["knowledge_sync"]:
        recommendations.append("Configure KNOWLEDGE_SYNC_TOKEN before connecting Dify sync workflows.")
    if not tokens["ops_read"]:
        recommendations.append("Configure OPS_READ_TOKEN before connecting Dify operations diagnosis workflows.")
    if not tokens["audit_read"]:
        recommendations.append("Configure AUDIT_READ_TOKEN before exposing audit or OpenAPI contract tools to Dify.")
    if not integrations["bookstack"]:
        recommendations.append("Complete BookStack API configuration before treating BookStack as the governed knowledge backend.")
    if not integrations["netdata"]:
        recommendations.append("NETDATA_BASE_URL is optional; configure it only after Netdata is deployed and access-controlled.")
    if not knowledge["ready"]:
        blocking_items.append("No local knowledge documents are loaded.")

    ready_for_dify = (
        knowledge["ready"]
        and tokens["knowledge_read"]
        and tokens["ops_read"]
        and tokens["audit_read"]
    )

    return {
        "status": "ready" if ready_for_dify and not blocking_items else "needs_configuration",
        "ready_for_dify": ready_for_dify,
        "knowledge": knowledge,
        "tokens_configured": tokens,
        "integrations_configured": integrations,
        "protection": protection,
        "blocking_items": blocking_items,
        "recommendations": recommendations,
        "safety_note": "This endpoint returns configuration presence only. It never returns token or secret values.",
    }
