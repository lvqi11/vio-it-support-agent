from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from app.config import get_settings


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_json(url: str, timeout: float) -> dict[str, Any]:
    request = Request(url, headers={"Accept": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        payload = response.read().decode("utf-8")
    data = json.loads(payload)
    return data if isinstance(data, dict) else {"data": data}


def _netdata_api(path: str) -> str:
    settings = get_settings()
    base_url = settings.netdata_base_url.strip().rstrip("/") + "/"
    return urljoin(base_url, path.lstrip("/"))


def build_ops_health_summary(knowledge_documents: int) -> dict[str, Any]:
    settings = get_settings()
    netdata_base_url = settings.netdata_base_url.strip()
    summary: dict[str, Any] = {
        "status": "ok",
        "generated_at": _utc_now(),
        "application": {
            "name": settings.app_name,
            "knowledge_documents": knowledge_documents,
            "llm_mode": "api" if settings.llm_api_key else "local-template",
        },
        "monitoring": {
            "provider": "netdata",
            "configured": bool(netdata_base_url),
            "reachable": False,
            "status": "not_configured",
            "summary": "Netdata is not configured. Set NETDATA_BASE_URL for the ops summary adapter.",
        },
    }

    if not netdata_base_url:
        return summary

    try:
        info = _get_json(_netdata_api("/api/v1/info"), settings.netdata_timeout_seconds)
        alarms = _get_json(_netdata_api("/api/v1/alarms?active"), settings.netdata_timeout_seconds)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        summary["status"] = "warning"
        summary["monitoring"].update(
            {
                "reachable": False,
                "status": "unreachable",
                "summary": f"Netdata is configured but not reachable from VI.O: {exc.__class__.__name__}.",
            }
        )
        return summary

    active_alarms = alarms.get("alarms", {})
    if isinstance(active_alarms, dict):
        alarm_count = len(active_alarms)
    elif isinstance(active_alarms, list):
        alarm_count = len(active_alarms)
    else:
        alarm_count = 0

    summary["status"] = "warning" if alarm_count else "ok"
    summary["monitoring"].update(
        {
            "reachable": True,
            "status": "warning" if alarm_count else "ok",
            "summary": "Netdata is reachable and has active alarms."
            if alarm_count
            else "Netdata is reachable and has no active alarms.",
            "netdata": {
                "version": info.get("version"),
                "hostname": info.get("hostname"),
                "active_alarm_count": alarm_count,
            },
        }
    )
    return summary
