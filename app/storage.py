from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LOG_DIR = Path("logs")
ASK_LOG = LOG_DIR / "ask.jsonl"
FEEDBACK_LOG = LOG_DIR / "feedback.jsonl"
VECTOR_OBSERVATION_LOG = LOG_DIR / "vector_observation.jsonl"


def append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    record = {"timestamp": datetime.now(timezone.utc).isoformat(), **payload}
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records = []
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if not line:
                continue
            records.append(json.loads(line))
    return records


def build_stats() -> dict[str, Any]:
    asks = read_jsonl(ASK_LOG)
    feedback = read_jsonl(FEEDBACK_LOG)
    unresolved = [item for item in asks if item.get("need_human")]
    negative_feedback = [item for item in feedback if item.get("rating") in {"not_useful", "unsafe", "wrong"}]
    return {
        "total_questions": len(asks),
        "need_human_count": len(unresolved),
        "feedback_count": len(feedback),
        "negative_feedback_count": len(negative_feedback),
        "recent_questions": asks[-10:],
        "recent_negative_feedback": negative_feedback[-10:],
    }
