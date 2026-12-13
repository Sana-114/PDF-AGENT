import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.harness import ResearchAgent
from app.agent.registry import skill_registry
from app.agent.skills import register_builtin_skills
from app.core.config import settings
from app.core.database import get_db
from app.embeddings import get_embedding_provider
from app.llm import get_llm_provider
from app.llm.base import LLMConfigurationError, LLMResponseError
from app.models.document import Document, DocumentStatus
from app.rerankers import get_reranker
from app.schemas.agent import (
    AgentStatus,
    AskRequest,
    AskResponse,
    SkillRead,
    TranslateRequest,
    TranslateResponse,
)
from app.schemas.comparison import (
    ComparisonScope,
    CrossPaperComparisonRead,
    CrossPaperComparisonRequest,
    DisputeReport,
    DisputeRequest,
    FeasibilityReport,
    FeasibilityRequest,
    HypothesisReport,
    HypothesisRequest,
    RelatedPaper,
    RelatedPaperRequest,
)
from app.schemas.conversation import (
    ConversationAskRequest,
    ConversationCreate,
    ConversationDetail,
    ConversationSummary,
    ConversationTurnRead,
)
from app.services.academic_translation import translate_protected_text
from app.services.automatic_comparison import automatic_comparison
from app.services.conversations import (
    ConversationNotFoundError,
    ConversationService,
    ConversationValidationError,
)
from app.services.dispute_discovery import discover_disputes
from app.services.hypothesis import check_hypothesis, hypothesis_sources
from app.services.metric_review import ReviewRequest, ReviewResult, review
from app.services.paper_comparison import PaperComparisonService
from app.services.research_feasibility import assess_idea, related_papers
from app.services.retrieval import HybridRetriever

router = APIRouter()


@router.get("/status", response_model=AgentStatus)
def get_agent_status() -> AgentStatus:
    register_builtin_skills()
    embedding = get_embedding_provider()
    reranker = get_reranker()
    try:
        provider = get_llm_provider()
        configured = provider.name == "extractive" or bool(provider.model)
        translation_configured = provider.supports_translation and bool(provider.model)
        provider_name = provider.name
        model = provider.model
    except LLMConfigurationError:
        configured = False
        translation_configured = False
        provider_name = settings.llm_provider
        model = settings.llm_model or None
    retrieval_mode = "hybrid_qdrant_rrf" if settings.vector_search_enabled else "lexical"
    if reranker.enabled:
        retrieval_mode = f"{retrieval_mode}+cross_encoder"
    return AgentStatus(
        provider=provider_name,
        model=model,
        llm_configured=configured,
        translation_configured=translation_configured,
        retrieval_mode=retrieval_mode,
        embedding_provider=embedding.name,
        embedding_model=embedding.model,
        reranker_provider=reranker.name,
        reranker_model=reranker.model or None,
        skills=[item.name for item in skill_registry.list()],
    )


@router.get("/skills", response_model=list[SkillRead])
def list_agent_skills() -> list[SkillRead]:
    register_builtin_skills()
    return [SkillRead.model_validate(item.public_dict()) for item in skill_registry.list()]


@router.post("/ask", response_model=AskResponse)
async def ask_agent(
    request: AskRequest, db: Annotated[Session, Depends(get_db)]
) -> AskResponse:
    agent = ResearchAgent(db)
    return await agent.ask(request)


def _comparison_documents(request: ComparisonScope, db: Session) -> list[Document]:
    documents = list(
        db.scalars(
            select(Document).where(
                Document.id.in_(request.document_ids),
                Document.status == DocumentStatus.READY,
            )
        ).all()
    )
    found = {item.id for item in documents}
    missing = [item for item in request.document_ids if item not in found]
    if missing:
        raise HTTPException(
            status_code=409,
            detail=f"有 {len(missing)} 篇文献不存在或尚未解析完成。",
        )
    order = {document_id: index for index, document_id in enumerate(request.document_ids)}
    documents.sort(key=lambda item: order[item.id])
    return documents


@router.post("/compare/related", response_model=list[RelatedPaper])
def find_related_papers(
    request: RelatedPaperRequest, db: Annotated[Session, Depends(get_db)]
) -> list[RelatedPaper]:
    return related_papers(db, _comparison_documents(request, db), request.idea)


@router.post("/compare/feasibility", response_model=FeasibilityReport)
async def check_feasibility(
    request: FeasibilityRequest, db: Annotated[Session, Depends(get_db)]
) -> FeasibilityReport:
    return await assess_idea(db, _comparison_documents(request, db), request.idea)


@router.post("/compare/hypothesis", response_model=HypothesisReport)
async def review_hypothesis(
    request: HypothesisRequest, db: Annotated[Session, Depends(get_db)]
) -> HypothesisReport:
    documents = _comparison_documents(request, db)
    local = await assess_idea(db, documents, request.idea)
    if local.preview.digest != request.digest:
        raise HTTPException(status_code=409, detail="核查范围或原文已变化，请重新分析选题。")
    sources = hypothesis_sources(local.contrasts, local.matches)
    return await check_hypothesis(request.hypothesis, sources)


@router.post("/compare/disputes", response_model=DisputeReport)
async def scan_disputes(
    request: DisputeRequest, db: Annotated[Session, Depends(get_db)]
) -> DisputeReport:
    documents = _comparison_documents(request, db)
    return await discover_disputes(db, documents, semantic=request.semantic)


@router.post("/compare", response_model=CrossPaperComparisonRead)
async def compare_documents(
    request: CrossPaperComparisonRequest,
    db: Annotated[Session, Depends(get_db)],
) -> CrossPaperComparisonRead:
    documents = _comparison_documents(request, db)
    checked = automatic_comparison(db, request.question, request.document_ids, documents=documents)
    if checked is not None:
        return checked
    return await PaperComparisonService(db).compare(
        documents,
        request.question,
        evidence_per_document=request.evidence_per_document,
    )


@router.post("/compare/conditions", response_model=ReviewResult)
def review_conditions(
    request: ReviewRequest, db: Annotated[Session, Depends(get_db)]
) -> ReviewResult:
    docs = db.scalars(select(Document).where(
        Document.id.in_(request.document_ids), Document.status == DocumentStatus.READY
    )).all()
    if len(docs) != 2:
        raise HTTPException(status_code=409, detail="所选论文尚未全部解析完成。")
    titles = {d.id: d.title or d.original_filename for d in docs}
    return review(request, titles, HybridRetriever(db), db)


@router.post(
    "/conversations",
    response_model=ConversationDetail,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    request: ConversationCreate,
    db: Annotated[Session, Depends(get_db)],
) -> ConversationDetail:
    try:
        return ConversationService(db).create(request)
    except ConversationValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(
    db: Annotated[Session, Depends(get_db)],
) -> list[ConversationSummary]:
    return ConversationService(db).list()


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> ConversationDetail:
    try:
        return ConversationService(db).get(conversation_id)
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conversation(
    conversation_id: str,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    try:
        ConversationService(db).delete(conversation_id)
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=ConversationTurnRead,
)
async def ask_conversation(
    conversation_id: str,
    request: ConversationAskRequest,
    db: Annotated[Session, Depends(get_db)],
) -> ConversationTurnRead:
    service = ConversationService(db)
    try:
        return await service.ask(conversation_id, request)
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/conversations/{conversation_id}/stream")
async def stream_conversation(
    conversation_id: str,
    request: ConversationAskRequest,
    db: Annotated[Session, Depends(get_db)],
) -> StreamingResponse:
    service = ConversationService(db)
    try:
        service.get(conversation_id)
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    async def events() -> AsyncIterator[str]:
        yield _sse_event(
            "status",
            {"phase": "retrieving", "message": "正在检索原文并生成受证据约束的回答…"},
        )
        try:
            turn = await service.ask(conversation_id, request)
        except Exception:
            db.rollback()
            yield _sse_event(
                "error",
                {"message": "问答生成失败，请稍后重试。"},
            )
            return

        yield _sse_event(
            "message_start",
            {
                "message_id": turn.assistant_message.id,
                "provider": turn.assistant_message.provider,
                "model": turn.assistant_message.model,
                "insufficient_evidence": turn.assistant_message.insufficient_evidence,
            },
        )
        answer = turn.assistant_message.content
        for offset in range(0, len(answer), 24):
            yield _sse_event("delta", {"text": answer[offset : offset + 24]})
            await asyncio.sleep(0)
        yield _sse_event(
            "claims",
            {"items": [item.model_dump(mode="json") for item in turn.assistant_message.claims]},
        )
        yield _sse_event(
            "evidence",
            {
                "items": [
                    item.model_dump(mode="json") for item in turn.assistant_message.evidence
                ]
            },
        )
        yield _sse_event(
            "trace",
            {"items": [item.model_dump(mode="json") for item in turn.assistant_message.trace]},
        )
        yield _sse_event("done", turn.model_dump(mode="json"))

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "X-Accel-Buffering": "no",
        },
    )


def _sse_event(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.post("/translate", response_model=TranslateResponse)
async def translate_selection(request: TranslateRequest) -> TranslateResponse:
    try:
        provider = get_llm_provider()
        result = await translate_protected_text(
            provider,
            request.text,
            request.source_language,
            request.target_language,
        )
    except LLMConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LLMResponseError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return TranslateResponse(
        translation=result.text,
        source_language=request.source_language,
        target_language=request.target_language,
        provider=provider.name,
        model=provider.model,
    )
