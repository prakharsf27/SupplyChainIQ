from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import AuthenticatedUser, require_roles
from app.db.session import get_db
from app.models import CopilotConversation, CopilotMessage
from app.schemas.ops import (
    CopilotChatRequest,
    CopilotConversationSummary,
    CopilotMessageItem,
    CopilotStatusResponse,
)
from app.services.copilot_service import (
    CopilotProviderUnavailableError,
    gather_grounded_context,
    get_allowlisted_tools,
    get_llm_provider,
)

router = APIRouter(
    prefix="/copilot",
    tags=["GenAI Copilot (Foundation)"],
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)


@router.get("/status", response_model=CopilotStatusResponse)
def copilot_status() -> CopilotStatusResponse:
    settings = get_settings()
    configured = settings.is_bedrock_configured
    return CopilotStatusResponse(
        provider="bedrock" if configured else "unavailable",
        bedrock_configured=configured,
        available_tools=get_allowlisted_tools(),
        message=(
            "Amazon Bedrock integration is scheduled for Phase 6. "
            "No fabricated AI responses are returned when unconfigured."
        ),
    )


@router.get("/conversations", response_model=list[CopilotConversationSummary])
def list_conversations(
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst", "viewer")),
    db: Session = Depends(get_db),
) -> list[CopilotConversationSummary]:
    rows = (
        db.execute(
            select(CopilotConversation)
            .where(CopilotConversation.user_id == user.id)
            .order_by(CopilotConversation.updated_at.desc())
        )
        .scalars()
        .all()
    )
    return [
        CopilotConversationSummary(
            id=r.id, title=r.title, created_at=r.created_at, updated_at=r.updated_at
        )
        for r in rows
    ]


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[CopilotMessageItem],
)
def get_conversation_messages(
    conversation_id: uuid.UUID,
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst", "viewer")),
    db: Session = Depends(get_db),
) -> list[CopilotMessageItem]:
    conv = db.execute(
        select(CopilotConversation).where(
            CopilotConversation.id == conversation_id,
            CopilotConversation.user_id == user.id,
        )
    ).scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    rows = (
        db.execute(
            select(CopilotMessage)
            .where(CopilotMessage.conversation_id == conversation_id)
            .order_by(CopilotMessage.created_at.asc())
        )
        .scalars()
        .all()
    )
    return [
        CopilotMessageItem(
            id=r.id,
            role=r.role,
            content=r.content,
            tool_sources=r.tool_sources,
            provider=r.provider,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/chat")
def copilot_chat(
    payload: CopilotChatRequest,
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst", "viewer")),
    db: Session = Depends(get_db),
) -> dict:
    # Persist user message and retrieve grounded context before invoking LLM provider.
    if payload.conversation_id:
        conv = db.execute(
            select(CopilotConversation).where(
                CopilotConversation.id == payload.conversation_id,
                CopilotConversation.user_id == user.id,
            )
        ).scalar_one_or_none()
        if conv is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found"
            )
    else:
        conv = CopilotConversation(user_id=user.id, title=payload.message[:80])
        db.add(conv)
        db.flush()

    context = gather_grounded_context(db, payload.message)
    db.add(
        CopilotMessage(
            conversation_id=conv.id,
            role="user",
            content=payload.message,
            tool_sources=None,
            provider="user",
        )
    )
    db.commit()

    provider = get_llm_provider()
    try:
        answer = provider.generate(payload.message, context_data=context, history=[])
    except CopilotProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{exc} (Conversation {conv.id} saved with grounded tool context: {list(context.keys())})",
        ) from exc

    msg = CopilotMessage(
        conversation_id=conv.id,
        role="assistant",
        content=answer,
        tool_sources=context,
        provider=provider.name,
    )
    db.add(msg)
    db.commit()
    return {
        "conversation_id": str(conv.id),
        "provider": provider.name,
        "answer": answer,
        "tool_sources": context,
    }
