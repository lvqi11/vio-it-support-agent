from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from app.storage import append_jsonl

SOURCE_CONFIG = Path("knowledge_sources/feishu_docs.json")
SYNC_LOG = Path("logs/feishu_sync.jsonl")


@dataclass(frozen=True)
class FeishuKnowledgeSource:
    id: str
    title: str
    url: str
    category: str
    target: Path
    owner: str
    status: str = "active"
    review_cycle: str = "monthly"
    keywords: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()


def load_feishu_sources(config_path: Path = SOURCE_CONFIG) -> list[FeishuKnowledgeSource]:
    if not config_path.exists():
        return []

    raw_items = json.loads(config_path.read_text(encoding="utf-8"))
    sources: list[FeishuKnowledgeSource] = []
    for item in raw_items:
        sources.append(
            FeishuKnowledgeSource(
                id=item["id"],
                title=item["title"],
                url=item["url"],
                category=item.get("category", "qa"),
                target=Path(item["target"]),
                owner=item.get("owner", "待补充"),
                status=item.get("status", "active"),
                review_cycle=item.get("review_cycle", "monthly"),
                keywords=tuple(item.get("keywords", [])),
                notes=tuple(item.get("notes", [])),
            )
        )
    return sources


def sync_feishu_knowledge(source_ids: set[str] | None = None) -> dict[str, Any]:
    sources = load_feishu_sources()
    selected = [source for source in sources if source.status == "active"]
    if source_ids is not None:
        selected = [source for source in selected if source.id in source_ids]

    results = [_sync_one_source(source) for source in selected]
    ok_count = sum(1 for item in results if item["ok"])
    summary = {
        "ok": ok_count == len(results),
        "total": len(results),
        "success_count": ok_count,
        "failed_count": len(results) - ok_count,
        "results": results,
    }
    append_jsonl(
        SYNC_LOG,
        {
            "total": summary["total"],
            "success_count": summary["success_count"],
            "failed_count": summary["failed_count"],
            "source_ids": [item["id"] for item in results],
        },
    )
    return summary


def _sync_one_source(source: FeishuKnowledgeSource) -> dict[str, Any]:
    try:
        content, revision_id = _fetch_feishu_markdown(source.url)
        rendered = _render_markdown(source, content, revision_id)
        source.target.parent.mkdir(parents=True, exist_ok=True)
        source.target.write_text(rendered, encoding="utf-8")
        return {
            "ok": True,
            "id": source.id,
            "title": source.title,
            "target": source.target.as_posix(),
            "revision_id": revision_id,
        }
    except Exception as exc:  # noqa: BLE001 - surface per-source sync errors to the UI.
        return {
            "ok": False,
            "id": source.id,
            "title": source.title,
            "target": source.target.as_posix(),
            "error": str(exc),
        }


def _fetch_feishu_markdown(url: str) -> tuple[str, int | None]:
    completed = subprocess.run(
        [
            "lark-cli.cmd",
            "docs",
            "+fetch",
            "--api-version",
            "v2",
            "--doc",
            url,
            "--doc-format",
            "markdown",
            "--format",
            "json",
        ],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip()
        raise RuntimeError(detail or f"lark-cli exited with {completed.returncode}")

    payload = json.loads(completed.stdout)
    if not payload.get("ok"):
        raise RuntimeError(json.dumps(payload.get("error", payload), ensure_ascii=False))

    document = payload["data"]["document"]
    return document.get("content", ""), document.get("revision_id")


def _render_markdown(source: FeishuKnowledgeSource, content: str, revision_id: int | None) -> str:
    synced_at = datetime.now().astimezone().isoformat(timespec="seconds")
    cleaned = _clean_markdown(content)
    keywords = ", ".join(source.keywords) if source.keywords else "待补充"
    notes = "\n".join(f"- {note}" for note in source.notes) if source.notes else "- 暂无补充说明"
    revision = revision_id if revision_id is not None else "unknown"

    return f"""---
source: feishu
source_url: {source.url}
source_revision_id: {revision}
owner: {source.owner}
category: {source.category}
status: {source.status}
review_cycle: {source.review_cycle}
last_synced_at: {synced_at}
---

# {source.title}

## 资料来源

- 飞书文档链接：{source.url}
- 飞书文档版本：{revision}
- 同步时间：{synced_at}
- 业务负责人：{source.owner}
- 关键词：{keywords}

## 运维补充说明

{notes}

## 安全边界

- 本知识库仅提供排障建议和操作指引，不自动执行真实运维操作。
- 涉及账号、权限、数据删除、加密系统、核心业务系统或生产变更时，必须转人工确认或走审批。
- 知识库内容与现场情况不一致时，以 IT 人员确认结果为准。

## 飞书原文同步内容

{cleaned}
"""


def _clean_markdown(content: str) -> str:
    lines = []
    previous_blank = False
    for line in content.splitlines():
        if re.match(r"^\s*!\[[^\]]*]\([^)]+\)\s*$", line):
            continue
        if "internal-api-drive-stream.feishu.cn" in line:
            continue
        stripped = line.rstrip()
        is_blank = not stripped
        if is_blank and previous_blank:
            continue
        lines.append(stripped)
        previous_blank = is_blank
    cleaned = "\n".join(lines).strip()
    cleaned = re.sub(r"^# .+\n+", "", cleaned, count=1)
    return cleaned or "飞书文档暂无可同步的文本内容。"
