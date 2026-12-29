from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import AuthenticatedUser, require_roles
from app.db.session import get_db
from app.models import CopilotConversation, CopilotMessage
from app.schemas.ops import (
    CopilotChatRequest,
    CopilotChatResponse,
    CopilotConversationCreateRequest,
    CopilotConversationRenameRequest,
    CopilotConversationSummary,
    CopilotMessageItem,
    CopilotStatusResponse,
)
from app.services.copilot_service import (
    CopilotAuthError,
    CopilotProviderUnavailableError,
    CopilotRateLimitError,
    CopilotTimeoutError,
    CopilotUpstreamError,
    get_llm_provider,
)
from app.services.copilot_tools import gather_grounded_context, get_allowlisted_tools

router = APIRouter(
    prefix="/copilot",
    tags=["GenAI Copilot (Gemini)"],
    dependencies=[Depends(require_roles("admin", "analyst", "viewer"))],
)


def _msg_to_item(m: CopilotMessage) -> CopilotMessageItem:
    return CopilotMessageItem(
        id=m.id,
        role=m.role,
        content=m.content,
        tool_sources=m.tool_sources,
        provider=m.provider,
        model_name=m.model_name,
        response_metadata=m.response_metadata,
        created_at=m.created_at,
    )


def _get_owned_conversation(
    db: Session,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
) -> CopilotConversation:
    conv = db.execute(
        select(CopilotConversation).where(
            CopilotConversation.id == conversation_id,
            CopilotConversation.user_id == user_id,
        )
    ).scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return conv


@router.get("/status", response_model=CopilotStatusResponse)
def copilot_status() -> CopilotStatusResponse:
    settings = get_settings()
    gemini_ok = settings.is_gemini_configured
    bedrock_ok = settings.is_bedrock_configured
    if gemini_ok:
        return CopilotStatusResponse(
            provider="gemini",
            gemini_configured=True,
            bedrock_configured=bedrock_ok,
            model_name=settings.gemini_model,
            available_tools=get_allowlisted_tools(),
            message=(
                f"Connected to Google Gemini ({settings.gemini_model}) with read-only "
                "database-aware analytics tools."
            ),
        )
    return CopilotStatusResponse(
        provider="unavailable",
        gemini_configured=False,
        bedrock_configured=bedrock_ok,
        model_name=None,
        available_tools=get_allowlisted_tools(),
        message="GEMINI_API_KEY is not configured. Set it in backend/.env to enable AI responses.",
    )


@router.post(
    "/conversations",
    response_model=CopilotConversationSummary,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    payload: CopilotConversationCreateRequest,
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst", "viewer")),
    db: Session = Depends(get_db),
) -> CopilotConversationSummary:
    conv = CopilotConversation(user_id=user.id, title=payload.title.strip())
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return CopilotConversationSummary(
        id=conv.id, title=conv.title, created_at=conv.created_at, updated_at=conv.updated_at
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


@router.patch("/conversations/{conversation_id}", response_model=CopilotConversationSummary)
def rename_conversation(
    conversation_id: uuid.UUID,
    payload: CopilotConversationRenameRequest,
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst", "viewer")),
    db: Session = Depends(get_db),
) -> CopilotConversationSummary:
    conv = _get_owned_conversation(db, conversation_id, user.id)
    conv.title = payload.title.strip()
    conv.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(conv)
    return CopilotConversationSummary(
        id=conv.id, title=conv.title, created_at=conv.created_at, updated_at=conv.updated_at
    )


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_conversation(
    conversation_id: uuid.UUID,
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst", "viewer")),
    db: Session = Depends(get_db),
) -> Response:
    conv = _get_owned_conversation(db, conversation_id, user.id)
    db.delete(conv)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[CopilotMessageItem],
)
def get_conversation_messages(
    conversation_id: uuid.UUID,
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst", "viewer")),
    db: Session = Depends(get_db),
) -> list[CopilotMessageItem]:
    _get_owned_conversation(db, conversation_id, user.id)
    rows = (
        db.execute(
            select(CopilotMessage)
            .where(CopilotMessage.conversation_id == conversation_id)
            .order_by(CopilotMessage.created_at.asc())
        )
        .scalars()
        .all()
    )
    return [_msg_to_item(r) for r in rows]


@router.post("/chat", response_model=CopilotChatResponse)
async def copilot_chat(
    payload: CopilotChatRequest,
    user: AuthenticatedUser = Depends(require_roles("admin", "analyst", "viewer")),
    db: Session = Depends(get_db),
) -> CopilotChatResponse:
    settings = get_settings()
    if payload.conversation_id:
        conv = _get_owned_conversation(db, payload.conversation_id, user.id)
    else:
        title = payload.message.strip()[:72]
        conv = CopilotConversation(user_id=user.id, title=title)
        db.add(conv)
        db.flush()

    # Load bounded recent conversation turns BEFORE appending the new message.
    recent_rows = (
        db.execute(
            select(CopilotMessage)
            .where(CopilotMessage.conversation_id == conv.id)
            .order_by(CopilotMessage.created_at.desc())
            .limit(settings.copilot_max_history_messages)
        )
        .scalars()
        .all()
    )
    history = [
        {"role": r.role, "content": r.content}
        for r in reversed(recent_rows)
        if r.role in ("user", "assistant")
    ]

    context = gather_grounded_context(
        db,
        payload.message,
        max_chars=settings.copilot_max_context_chars,
    )

    user_msg = CopilotMessage(
        conversation_id=conv.id,
        role="user",
        content=payload.message.strip(),
        tool_sources=None,
        provider="user",
        model_name=None,
        response_metadata=None,
    )
    db.add(user_msg)
    conv.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(user_msg)

    provider = get_llm_provider()
    try:
        result = await provider.generate(
            prompt=payload.message,
            context_data=context,
            history=history,
        )
    except CopilotProviderUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except CopilotRateLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)
        ) from exc
    except CopilotTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(exc)
        ) from exc
    except (CopilotAuthError, CopilotUpstreamError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc

    assistant_msg = CopilotMessage(
        conversation_id=conv.id,
        role="assistant",
        content=result.text,
        tool_sources=context,
        provider=result.provider,
        model_name=result.model_name,
        response_metadata=result.metadata,
    )
    db.add(assistant_msg)
    conv.updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(assistant_msg)

    return CopilotChatResponse(
        conversation_id=conv.id,
        conversation_title=conv.title,
        user_message=_msg_to_item(user_msg),
        assistant_message=_msg_to_item(assistant_msg),
        provider=result.provider,
        model_name=result.model_name,
        tools_used=list(context.keys()),
    )
