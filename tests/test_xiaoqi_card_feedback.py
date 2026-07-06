from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest

from app.feishu_card_feedback import FeishuCardCallbackError, handle_xiaoqi_card_callback
from scripts.run_feishu_bot import _extract_dify_answer
from scripts.run_feishu_dify_workers import _clean_feishu_answer, _feedback_card
from scripts.xiaoqi_queue import complete_task, enqueue_task


def test_feedback_card_contains_callback_buttons() -> None:
    card = _feedback_card(answer="测试回答", task_id=12, event_id="evt-question")
    columns = card["body"]["elements"][3]["columns"]
    up_value = columns[0]["elements"][0]["behaviors"][0]["value"]
    down_value = columns[1]["elements"][0]["behaviors"][0]["value"]

    assert card["schema"] == "2.0"
    assert up_value == {
        "source": "xiaoqi_feedback",
        "rating": "up",
        "task_id": 12,
        "question_event_id": "evt-question",
    }
    assert down_value["rating"] == "down"
    assert down_value["task_id"] == 12


def test_clean_feishu_answer_removes_markdown_noise() -> None:
    answer = "### 标题\n1. **单据类型**：都需要选择。\n2. `币种`：人民币。\n\n\n结论"
    cleaned = _clean_feishu_answer(answer)

    assert "###" not in cleaned
    assert "**" not in cleaned
    assert "`" not in cleaned
    assert "1. 单据类型：都需要选择。" in cleaned
    assert "2. 币种：人民币。" in cleaned


def test_empty_dify_outputs_do_not_become_json_reply() -> None:
    assert _extract_dify_answer({"data": {"outputs": {}}}) == ""
    assert _extract_dify_answer({"data": {"outputs": {"result": {}}}}) == ""
    assert _clean_feishu_answer("{}") != "{}"


def test_card_callback_records_feedback_for_task(tmp_path) -> None:
    db_path = tmp_path / "queue.sqlite3"
    status, task_id = enqueue_task(
        db_path=db_path,
        event_id="evt-question",
        message_id="om-question",
        chat_id="oc-chat",
        question="怎么登录 OMS？",
        backend_question="怎么登录 OMS？",
    )
    assert status == "queued"
    assert task_id is not None
    complete_task(db_path=db_path, task_id=task_id, answer_chars=10)

    result = handle_xiaoqi_card_callback(
        _callback_payload(task_id=task_id, event_id="evt-card-up", rating="up"),
        verification_token="verify-token",
        queue_db=db_path,
    )

    assert result["status"] == "recorded"
    with closing(sqlite3.connect(db_path)) as conn:
        row = conn.execute("select task_id, rating, comment from xiaoqi_feedback").fetchone()
    assert row == (task_id, "up", "card_button")


def test_card_callback_is_idempotent(tmp_path) -> None:
    db_path = tmp_path / "queue.sqlite3"
    payload = _callback_payload(task_id=99, event_id="evt-card-down", rating="down")

    first = handle_xiaoqi_card_callback(payload, verification_token="verify-token", queue_db=db_path)
    second = handle_xiaoqi_card_callback(payload, verification_token="verify-token", queue_db=db_path)

    assert first["status"] == "recorded"
    assert second["status"] == "duplicate"


def test_card_callback_rejects_bad_token(tmp_path) -> None:
    with pytest.raises(FeishuCardCallbackError):
        handle_xiaoqi_card_callback(
            _callback_payload(task_id=1, event_id="evt-card", rating="up"),
            verification_token="expected-token",
            queue_db=tmp_path / "queue.sqlite3",
        )


def _callback_payload(task_id: int, event_id: str, rating: str) -> dict:
    return {
        "schema": "2.0",
        "header": {
            "event_id": event_id,
            "token": "verify-token",
            "event_type": "card.action.trigger",
        },
        "event": {
            "operator": {"open_id": "ou-user"},
            "action": {
                "tag": "button",
                "value": {"source": "xiaoqi_feedback", "rating": rating, "task_id": task_id},
            },
            "context": {"open_message_id": "om-card", "open_chat_id": "oc-chat"},
        },
    }


def test_clean_feishu_answer_keeps_readable_list_spacing() -> None:
    answer = "Intro\n1. **First**\n- child line\n2. `Second`\n---\n3. Third"
    cleaned = _clean_feishu_answer(answer)

    assert "**" not in cleaned
    assert "`" not in cleaned
    assert "---" not in cleaned
    assert "- child line" in cleaned
    assert "\n\n2. Second" in cleaned
    assert "\n\n3. Third" in cleaned
