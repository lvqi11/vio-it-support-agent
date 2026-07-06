from __future__ import annotations

import re

BOT_NAME = "飞书小奇"

IDENTITY_ANSWER = (
    "我是飞书小奇，是一款由主人开发的强大运维智能体。"
    "我可以帮助你查询 IT 运维知识库、按 SOP 排查常见问题、识别账号和权限类风险、"
    "整理工单描述、生成处理建议，并协助 IT 团队沉淀反馈和知识库内容。"
    "目前我重点支持飞书、云文档、多维表格、视频会议、邮箱、假勤、VPN、打印扫描、共享盘等企业办公场景。"
    "涉及账号权限、数据删除、生产变更或高风险操作时，我会提醒你走人工确认或审批流程。"
)

IDENTITY_PATTERNS = (
    "你是谁",
    "你是誰",
    "你叫什么",
    "你叫什麼",
    "你能做什么",
    "你能做什麼",
    "能做什么",
    "能做什麼",
    "介绍一下自己",
    "介紹一下自己",
    "自我介绍",
    "自我介紹",
    "飞书小奇是谁",
    "飛書小奇是誰",
)


def _normalize_question(question: str) -> str:
    normalized = question.strip().lower()
    normalized = re.sub(r"@[\w\u4e00-\u9fff.-]+", "", normalized)
    normalized = re.sub(r"\s+", "", normalized)
    return normalized


def is_identity_question(question: str) -> bool:
    normalized = _normalize_question(question)
    if not normalized:
        return False
    return any(pattern in normalized for pattern in IDENTITY_PATTERNS)


def build_identity_answer() -> str:
    return IDENTITY_ANSWER
