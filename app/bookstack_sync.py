from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from app.bookstack_client import BookStackClient
from app.storage import append_jsonl

BOOKSTACK_SOURCE_CONFIG = Path("knowledge_sources/bookstack_pages.json")
BOOKSTACK_SYNC_LOG = Path("logs/bookstack_sync.jsonl")


def load_bookstack_sources(config_path: Path = BOOKSTACK_SOURCE_CONFIG) -> list[dict[str, Any]]:
    if not config_path.exists():
        return []
    return json.loads(config_path.read_text(encoding="utf-8"))


def sync_bookstack_knowledge() -> dict[str, Any]:
    client = BookStackClient()
    sources = [item for item in load_bookstack_sources() if item.get("status", "active") == "active"]
    results = []
    for source in sources:
        try:
            target = Path(source["target"])
            markdown = client.read_page_markdown(int(source["page_id"]))
            rendered = _render(source, markdown)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(rendered, encoding="utf-8")
            results.append({"ok": True, "page_id": source["page_id"], "title": source.get("title"), "target": source["target"]})
        except Exception as exc:  # noqa: BLE001 - keep per-page sync status visible.
            results.append({"ok": False, "page_id": source.get("page_id"), "title": source.get("title"), "target": source.get("target"), "error": str(exc)})

    ok_count = sum(1 for item in results if item["ok"])
    summary = {
        "ok": ok_count == len(results),
        "total": len(results),
        "success_count": ok_count,
        "failed_count": len(results) - ok_count,
        "results": results,
    }
    append_jsonl(
        BOOKSTACK_SYNC_LOG,
        {
            "total": summary["total"],
            "success_count": summary["success_count"],
            "failed_count": summary["failed_count"],
            "page_ids": [item.get("page_id") for item in results],
        },
    )
    return summary


def _render(source: dict[str, Any], markdown: str) -> str:
    synced_at = datetime.now().astimezone().isoformat(timespec="seconds")
    content = re.sub(r"\A---\n.*?\n---\n+", "", markdown, count=1, flags=re.DOTALL).strip()
    return f"""---
source: bookstack
bookstack_page_id: {source["page_id"]}
owner: {source.get("owner", "待补充")}
category: {source.get("category", "qa")}
status: {source.get("status", "active")}
last_synced_at: {synced_at}
---

{content}
"""
