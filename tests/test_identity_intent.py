from app.knowledge import KnowledgeBase
from app.orchestrator import Orchestrator


def test_identity_question_returns_xiaoqi_intro() -> None:
    orchestrator = Orchestrator(KnowledgeBase())
    result = orchestrator.handle_question("@飞书小奇，你是谁？你能做什么", response_style="concise")

    assert "我是飞书小奇" in result.answer
    assert "主人开发" in result.answer
    assert "强大运维智能体" in result.answer
    assert "IT 运维知识库" in result.answer
    assert result.results == []
    assert result.ticket_draft is None
