from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.requests import Request
from starlette.responses import Response

from app.audit import append_security_audit, is_protected_path, read_recent_security_audit
from app.bookstack_sync import BOOKSTACK_SYNC_LOG, load_bookstack_sources, sync_bookstack_knowledge
from app.config import get_settings
from app.dify_contract import build_dify_openapi_spec, build_dify_tool_contract
from app.errors import install_error_handlers
from app.feishu_card_feedback import FeishuCardCallbackError, handle_xiaoqi_card_callback
from app.feishu_sync import SYNC_LOG, load_feishu_sources, sync_feishu_knowledge
from app.knowledge import KnowledgeBase
from app.orchestrator import Orchestrator
from app.ops_monitoring import build_ops_health_summary
from app.rate_limit import SlidingWindowRateLimiter
from app.readiness import build_enterprise_readiness
from app.schemas import AskRequest, AskResponse, FeedbackRequest, SourceDocument, TicketRequest
from app.security import require_scope
from app.storage import ASK_LOG, FEEDBACK_LOG, append_jsonl, build_stats, read_jsonl
from app.ticket import build_ticket_draft
from app.vector_observer import vector_observer

settings = get_settings()
app = FastAPI(title=settings.app_name)
install_error_handlers(app)
knowledge_base = KnowledgeBase()
orchestrator = Orchestrator(knowledge_base)
ask_rate_limiter = SlidingWindowRateLimiter()

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.middleware("http")
async def request_id_and_audit_middleware(request: Request, call_next) -> Response:
    request_id = request.headers.get("X-Request-ID") or uuid4().hex
    request.state.request_id = request_id
    if request.url.path == "/api/ask" and request.method == "POST":
        client = request.client.host if request.client else "unknown"
        allowed, retry_after = ask_rate_limiter.allow(client, get_settings().ask_rate_limit_per_minute)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "error": {
                        "code": "rate_limited",
                        "message": "Too many requests. Please retry later.",
                        "request_id": request_id,
                    }
                },
                headers={"X-Request-ID": request_id, "Retry-After": str(retry_after)},
            )

    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id

    if is_protected_path(request.url.path):
        append_security_audit(
            {
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "client": request.client.host if request.client else None,
                "user_agent": request.headers.get("User-Agent", ""),
                "auth_mode": "admin"
                if request.headers.get("X-Admin-Token")
                else "service"
                if request.headers.get("X-Service-Token")
                else "none",
            }
        )

    return response


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return Path("static/index.html").read_text(encoding="utf-8")


@app.get("/health")
def health() -> dict[str, object]:
    return {
        "status": "ok",
        "app": settings.app_name,
        "knowledge_documents": len(knowledge_base.documents),
        "llm_mode": "api" if settings.llm_api_key else "local-template",
        "vector_observer_enabled": get_settings().vector_search_enabled,
    }


@app.post("/api/ask", response_model=AskResponse)
def ask(payload: AskRequest) -> AskResponse:
    result = orchestrator.handle_question(payload.question, payload.user, payload.department, payload.response_style)

    sources = [
        SourceDocument(
            title=item.document.title,
            category=item.document.category,
            path=item.document.path,
            score=item.score,
            excerpt=item.excerpt,
        )
        for item in result.results
    ]
    response = AskResponse(
        question=payload.question,
        intent=result.classification.intent,
        risk_level=result.classification.risk_level,
        need_human=result.classification.need_human,
        answer=result.answer,
        sources=sources,
        ticket_draft=result.ticket_draft,
    )
    append_jsonl(
        ASK_LOG,
        {
            "question": payload.question,
            "user": payload.user,
            "department": payload.department,
            "intent": response.intent,
            "risk_level": response.risk_level,
            "need_human": response.need_human,
            "source_count": len(response.sources),
            "response_style": payload.response_style,
        },
    )
    vector_observer.observe(payload.question, result.results)
    return response


@app.post("/api/ticket")
def ticket(payload: TicketRequest) -> dict[str, str]:
    return build_ticket_draft(payload.description, payload.user, payload.department)


@app.post("/api/feedback")
def feedback(payload: FeedbackRequest) -> dict[str, str]:
    append_jsonl(FEEDBACK_LOG, payload.model_dump())
    return {"status": "ok", "message": "反馈已记录，会用于后续优化知识库和回答质量。"}


@app.post("/api/feishu/card-callback")
async def feishu_card_callback(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
        result = handle_xiaoqi_card_callback(
            payload,
            verification_token=get_settings().feishu_card_verification_token,
        )
        return JSONResponse(content=result)
    except FeishuCardCallbackError as exc:
        return JSONResponse(
            status_code=403,
            content={
                "toast": {
                    "type": "error",
                    "content": "反馈暂时无法记录，请联系 IT。",
                    "i18n": {"zh_cn": "反馈暂时无法记录，请联系 IT。", "en_us": "Feedback is unavailable."},
                },
                "error": str(exc),
            },
        )


@app.get("/api/stats")
def stats() -> dict[str, object]:
    return build_stats()


@app.post("/api/reload-knowledge")
def reload_knowledge(_: None = Depends(require_scope("knowledge:sync"))) -> dict[str, object]:
    knowledge_base.reload()
    return {"status": "ok", "knowledge_documents": len(knowledge_base.documents)}


@app.get("/api/knowledge-sources")
def knowledge_sources(_: None = Depends(require_scope("knowledge:read"))) -> dict[str, object]:
    sources = load_feishu_sources()
    return {
        "total": len(sources),
        "sources": [
            {
                "id": source.id,
                "title": source.title,
                "url": source.url,
                "category": source.category,
                "target": source.target.as_posix(),
                "owner": source.owner,
                "status": source.status,
                "review_cycle": source.review_cycle,
                "keywords": list(source.keywords),
            }
            for source in sources
        ],
    }


@app.post("/api/sync-feishu-knowledge")
def sync_feishu_sources(_: None = Depends(require_scope("knowledge:sync"))) -> dict[str, object]:
    result = sync_feishu_knowledge()
    knowledge_base.reload()
    return {**result, "knowledge_documents": len(knowledge_base.documents)}


@app.get("/api/bookstack-sources")
def bookstack_sources(_: None = Depends(require_scope("knowledge:read"))) -> dict[str, object]:
    sources = load_bookstack_sources()
    return {"total": len(sources), "sources": sources}


@app.get("/api/admin/knowledge-dashboard")
def knowledge_dashboard(_: None = Depends(require_scope("knowledge:read"))) -> dict[str, object]:
    bookstack_sources_data = load_bookstack_sources()
    feishu_sources_data = load_feishu_sources()
    feishu_records = read_jsonl(SYNC_LOG)
    bookstack_records = read_jsonl(BOOKSTACK_SYNC_LOG)
    return {
        "knowledge_documents": len(knowledge_base.documents),
        "bookstack": {
            "source_count": len(bookstack_sources_data),
            "active_count": sum(1 for item in bookstack_sources_data if item.get("status", "active") == "active"),
            "last_sync": bookstack_records[-1] if bookstack_records else None,
        },
        "feishu": {
            "source_count": len(feishu_sources_data),
            "active_count": sum(1 for item in feishu_sources_data if item.status == "active"),
            "last_sync": feishu_records[-1] if feishu_records else None,
        },
    }


@app.get("/api/admin/ops/health-summary")
def ops_health_summary(_: None = Depends(require_scope("ops:read"))) -> dict[str, object]:
    return build_ops_health_summary(len(knowledge_base.documents))


@app.get("/api/admin/audit-events")
def audit_events(_: None = Depends(require_scope("audit:read"))) -> dict[str, object]:
    records = read_recent_security_audit()
    return {"total": len(records), "events": records}


@app.get("/api/admin/dify/tool-contract")
def dify_tool_contract(_: None = Depends(require_scope("audit:read"))) -> dict[str, object]:
    return build_dify_tool_contract()


@app.get("/api/admin/dify/openapi.json")
def dify_openapi_spec(request: Request, _: None = Depends(require_scope("audit:read"))) -> dict[str, object]:
    server_url = str(request.base_url).rstrip("/")
    return build_dify_openapi_spec(server_url)


@app.get("/api/admin/readiness")
def enterprise_readiness(_: None = Depends(require_scope("audit:read"))) -> dict[str, object]:
    return build_enterprise_readiness(len(knowledge_base.documents))


@app.post("/api/sync-bookstack-knowledge")
def sync_bookstack_sources(_: None = Depends(require_scope("knowledge:sync"))) -> dict[str, object]:
    result = sync_bookstack_knowledge()
    knowledge_base.reload()
    return {**result, "knowledge_documents": len(knowledge_base.documents)}


@app.get("/api/sync-history")
def sync_history(_: None = Depends(require_scope("audit:read"))) -> dict[str, object]:
    feishu_records = read_jsonl(SYNC_LOG)
    bookstack_records = read_jsonl(BOOKSTACK_SYNC_LOG)
    return {
        "total": len(feishu_records) + len(bookstack_records),
        "feishu_recent": feishu_records[-10:],
        "bookstack_recent": bookstack_records[-10:],
        "recent": (feishu_records + bookstack_records)[-10:],
    }
