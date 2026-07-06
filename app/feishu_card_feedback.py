from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.xiaoqi_queue import DEFAULT_QUEUE_DB, record_feedback


class FeishuCardCallbackError(ValueError):
    pass


def handle_xiaoqi_card_callback(
    payload: dict[str, Any],
    *,
    verification_token: str,
    queue_db: str | Path = DEFAULT_QUEUE_DB,
) -> dict[str, Any]:
    _verify_token(payload, verification_token)

    if _is_url_verification(payload):
        challenge = str(payload.get("challenge") or payload.get("event", {}).get("challenge") or "")
        return {"challenge": challenge}

    header = payload.get("header") if isinstance(payload.get("header"), dict) else {}
    event = payload.get("event") if isinstance(payload.get("event"), dict) else {}
    event_type = str(header.get("event_type") or payload.get("type") or "")
    if event_type != "card.action.trigger":
        raise FeishuCardCallbackError(f"unsupported callback type: {event_type or 'unknown'}")

    action = event.get("action") if isinstance(event.get("action"), dict) else {}
    value = action.get("value") if isinstance(action.get("value"), dict) else {}
    if value.get("source") != "xiaoqi_feedback":
        raise FeishuCardCallbackError("unsupported card action source")

    rating = str(value.get("rating") or "")
    if rating not in {"up", "down"}:
        raise FeishuCardCallbackError("unsupported feedback rating")

    task_id = _optional_int(value.get("task_id"))
    context = event.get("context") if isinstance(event.get("context"), dict) else {}
    operator = event.get("operator") if isinstance(event.get("operator"), dict) else {}
    event_id = str(header.get("event_id") or "")
    message_id = str(context.get("open_message_id") or "")
    chat_id = str(context.get("open_chat_id") or "")
    sender_id = str(operator.get("open_id") or operator.get("user_id") or "")
    if not event_id or not message_id or not chat_id:
        raise FeishuCardCallbackError("missing callback identity fields")

    status, feedback_id = record_feedback(
        db_path=queue_db,
        event_id=event_id,
        message_id=message_id,
        chat_id=chat_id,
        sender_id=sender_id,
        rating=rating,
        comment="card_button",
        task_id=task_id,
    )
    return _toast_response(rating=rating, status=status, feedback_id=feedback_id)


def _verify_token(payload: dict[str, Any], verification_token: str) -> None:
    header = payload.get("header") if isinstance(payload.get("header"), dict) else {}
    token = str(header.get("token") or payload.get("token") or "")
    if not verification_token:
        raise FeishuCardCallbackError("FEISHU_CARD_VERIFICATION_TOKEN is not configured")
    if token != verification_token:
        raise FeishuCardCallbackError("invalid verification token")


def _is_url_verification(payload: dict[str, Any]) -> bool:
    callback_type = str(payload.get("type") or "")
    header = payload.get("header") if isinstance(payload.get("header"), dict) else {}
    event_type = str(header.get("event_type") or "")
    return callback_type == "url_verification" or event_type == "url_verification"


def _optional_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _toast_response(rating: str, status: str, feedback_id: int | None) -> dict[str, Any]:
    if status == "duplicate":
        content = "这次反馈已经记录过了。"
    elif rating == "up":
        content = "已记录：这条回答有帮助。"
    else:
        content = "已记录：这条回答没帮上忙，我们会继续优化。"
    return {
        "toast": {
            "type": "success",
            "content": content,
            "i18n": {"zh_cn": content, "en_us": "Feedback recorded."},
        },
        "feedback_id": feedback_id,
        "status": status,
    }
