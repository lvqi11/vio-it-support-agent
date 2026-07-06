from __future__ import annotations

from scripts.run_feishu_bot import _format_chat_reply, _format_special_chat_reply, _looks_like_follow_up


def test_standalone_short_topic_is_not_treated_as_follow_up() -> None:
    assert not _looks_like_follow_up("云文档功能")
    assert not _looks_like_follow_up("21楼打印机用不了")
    assert not _looks_like_follow_up("VPN连不上")


def test_explicit_follow_up_is_still_treated_as_follow_up() -> None:
    assert _looks_like_follow_up("具体点")
    assert _looks_like_follow_up("下一步")
    assert _looks_like_follow_up("还是不行")


def test_topic_drift_blocks_follow_up_context() -> None:
    assert not _looks_like_follow_up("下一步云文档", "视频会议怎么使用")
    assert not _looks_like_follow_up("继续看21楼打印机", "云文档功能")
    assert not _looks_like_follow_up("VPN还是不行", "21楼打印机用不了")


def test_same_topic_follow_up_can_keep_context() -> None:
    assert _looks_like_follow_up("下一步", "视频会议怎么使用")
    assert _looks_like_follow_up("还是不行", "21楼打印机用不了")


def test_generic_chat_reply_uses_numbered_template() -> None:
    reply = _format_chat_reply(
        {
            "intent": "知识咨询",
            "risk_level": "低",
            "need_human": False,
            "answer": "建议处理：\n1. 打开设置\n2. 点击添加打印机\n\n参考依据：\n21F 打印机连接指引",
            "sources": [{"title": "21F 打印机连接指引", "path": "knowledge_base/sop/printer_21f_connection.md"}],
        }
    )
    assert "问题判断" not in reply
    assert "建议处理" not in reply
    assert "仍未解决" not in reply
    assert "帮助链接" not in reply
    assert "参考依据" not in reply
    assert "1. 打开设置。" in reply
    assert "2. 点击添加打印机。" in reply
    assert "4. 查看详情：" in reply
    assert "21F 打印机连接指引（内部知识库）" in reply


def test_video_meeting_join_reply_uses_business_template() -> None:
    reply = _format_special_chat_reply(
        "怎么加入视频会议",
        {
            "sources": [
                {
                    "title": "通过网页加入飞书视频会议",
                    "path": "knowledge_base/systems/feishu/video_meeting/start_join/360049067679_article.md",
                }
            ]
        },
    )
    assert "1. 发起会议：" in reply
    assert "2. 加入会议：" in reply
    assert "通过会议 ID：访问 https://vc.feishu.cn" in reply
    assert "帮助链接：" not in reply


def test_bitable_create_reply_uses_business_template() -> None:
    reply = _format_special_chat_reply(
        "怎么创建多维表格",
        {
            "sources": [
                {
                    "title": "多维表格快速入门",
                    "path": "knowledge_base/systems/feishu/bitable/index.md",
                }
            ]
        },
    )
    assert "1. 创建入口：" in reply
    assert "2. 选择方式：" in reply
    assert "3. 配置表格：" in reply
    assert "4. 权限与发布：" in reply
    assert "问题判断" not in reply
    assert "建议处理" not in reply
    assert "仍未解决" not in reply
    assert "帮助链接" not in reply
