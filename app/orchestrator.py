from __future__ import annotations

from dataclasses import dataclass

from app.identity import build_identity_answer, is_identity_question
from app.knowledge import KnowledgeBase, SearchResult
from app.llm import build_clarifying_question, generate_answer
from app.risk import Classification, classify_question
from app.ticket import build_ticket_draft


@dataclass
class OrchestrationResult:
    classification: Classification
    results: list[SearchResult]
    answer: str
    ticket_draft: dict[str, str] | None
    needs_clarification: bool


class Orchestrator:
    def __init__(self, knowledge_base: KnowledgeBase) -> None:
        self.knowledge_base = knowledge_base

    def handle_question(
        self,
        question: str,
        user: str | None = None,
        department: str | None = None,
        response_style: str = "full",
    ) -> OrchestrationResult:
        classification = classify_question(question)
        if is_identity_question(question):
            return OrchestrationResult(
                classification=classification,
                results=[],
                answer=build_identity_answer(),
                ticket_draft=None,
                needs_clarification=False,
            )

        results = self.knowledge_base.search(question)
        answer = generate_answer(question, classification, results, response_style=response_style)
        ticket_draft = None
        needs_clarification = not results

        if classification.need_human or needs_clarification:
            ticket_draft = build_ticket_draft(question, user, department)
            if needs_clarification:
                answer = f"{answer}\n\n### 澄清问题\n{build_clarifying_question(question, results)}"

        return OrchestrationResult(
            classification=classification,
            results=results,
            answer=answer,
            ticket_draft=ticket_draft,
            needs_clarification=needs_clarification,
        )
