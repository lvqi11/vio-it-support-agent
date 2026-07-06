from __future__ import annotations

from collections.abc import Callable
from secrets import compare_digest
from typing import Annotated

from fastapi import Header, HTTPException

from app.config import get_settings


SCOPE_TOKEN_FIELDS = {
    "knowledge:read": "knowledge_read_token",
    "knowledge:sync": "knowledge_sync_token",
    "ops:read": "ops_read_token",
    "audit:read": "audit_read_token",
    "ticket:create": "ticket_create_token",
}


def _token_matches(candidate: str | None, expected: str) -> bool:
    expected = expected.strip()
    return bool(expected and candidate and compare_digest(candidate, expected))


def _admin_token_matches(candidate: str | None) -> bool:
    settings = get_settings()
    return _token_matches(candidate, settings.admin_token)


def require_admin(x_admin_token: Annotated[str | None, Header(alias="X-Admin-Token")] = None) -> None:
    settings = get_settings()
    if not settings.admin_token.strip():
        raise HTTPException(status_code=503, detail="Admin token is not configured.")
    if not _admin_token_matches(x_admin_token):
        raise HTTPException(status_code=403, detail="Admin permission is required.")


def require_scope(scope: str) -> Callable[..., None]:
    if scope not in SCOPE_TOKEN_FIELDS:
        raise ValueError(f"Unsupported service token scope: {scope}")

    def dependency(
        x_admin_token: Annotated[str | None, Header(alias="X-Admin-Token")] = None,
        x_service_token: Annotated[str | None, Header(alias="X-Service-Token")] = None,
    ) -> None:
        settings = get_settings()
        if _admin_token_matches(x_admin_token):
            return

        scoped_token = str(getattr(settings, SCOPE_TOKEN_FIELDS[scope], "")).strip()
        if not scoped_token and not settings.admin_token.strip():
            raise HTTPException(status_code=503, detail=f"No token is configured for scope {scope}.")
        if not _token_matches(x_service_token, scoped_token):
            raise HTTPException(status_code=403, detail=f"Service token scope {scope} is required.")

    return dependency
