from __future__ import annotations

from pathlib import Path
from typing import Any

from app.storage import append_jsonl, read_jsonl


SECURITY_AUDIT_LOG = Path("logs") / "security_audit.jsonl"


PROTECTED_PREFIXES = (
    "/api/admin/",
    "/api/reload-knowledge",
    "/api/knowledge-sources",
    "/api/sync-feishu-knowledge",
    "/api/bookstack-sources",
    "/api/sync-bookstack-knowledge",
    "/api/sync-history",
)



def is_protected_path(path: str) -> bool:
    return any(path.startswith(prefix) for prefix in PROTECTED_PREFIXES)


def append_security_audit(payload: dict[str, Any]) -> None:
    append_jsonl(SECURITY_AUDIT_LOG, payload)


def read_recent_security_audit(limit: int = 50) -> list[dict[str, Any]]:
    records = read_jsonl(SECURITY_AUDIT_LOG)
    return records[-limit:]
