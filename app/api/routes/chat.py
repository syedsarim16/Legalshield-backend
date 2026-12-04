from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...core.config import get_settings
from ...db.session import get_db
from ..deps import require_roles
from ...models import ChatMessage, ChatSession, User, UserRole
from ...schemas import (
    ChatMessageRequest,
    ChatMessageResponse,
    ChatSessionDetail,
    ChatSessionOut,
    ChatSource,
)
from ...core.security import utcnow
from ...services.chat import MAX_HISTORY_TURNS, HistoryTurn, answer_question
from ...services.ratelimit import rate_limiter

router = APIRouter(prefix="/chat", tags=["chat"])

citizen_only = require_roles(UserRole.CITIZEN)


def _own_session(db: Session, user: User, session_id: int) -> ChatSession:
    """Conversations are private: another user's id is indistinguishable from a missing one."""
    session = db.get(ChatSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return session


def _stored_history(db: Session, session: ChatSession) -> list[HistoryTurn]:
    rows = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.id.desc())
        .limit(MAX_HISTORY_TURNS)
    ).all()
    return [HistoryTurn(row.role, row.content, row.cited_section_ids) for row in reversed(rows)]


@router.post("/messages", response_model=ChatMessageResponse)
def chat_message(
    data: ChatMessageRequest,
    current_user: User = Depends(citizen_only),
    db: Session = Depends(get_db),
) -> ChatMessageResponse:
    settings = get_settings()
    rate_limiter.hit(
        db,
        f"chat:{current_user.id}",
        limit=settings.chat_rate_limit,
        window_seconds=settings.chat_rate_window_minutes * 60,
        detail="Chat limit reached. Please try again later.",
    )
    question = data.question
    if data.session_id is not None:
        session = _own_session(db, current_user, data.session_id)
        history = _stored_history(db, session)
    else:
        session = ChatSession(user_id=current_user.id, title=question[:120])
        db.add(session)
        db.flush()
        # Older clients send the conversation themselves; it carries no citation ids.
        history = [HistoryTurn(turn.role, turn.content) for turn in (data.messages or [])[:-1]]

    result = answer_question(db, question=question, language_hint=data.language, history=history)
    cited_ids = [record.id for record in result["sources"]]
    db.add(ChatMessage(session_id=session.id, role="user", content=question, language=result["language"]))
    reply = ChatMessage(
        session_id=session.id,
        role="assistant",
        content=result["answer"],
        language=result["language"],
        covered=result["covered"],
        refused=result["refused"],
        cited_section_ids=cited_ids,
    )
    db.add(reply)
    session.updated_at = utcnow()
    db.commit()

    sources = [
        ChatSource(
            section_id=record.id,
            citation=f"{record.law} § {record.section_number}",
            title=record.title,
            excerpt=record.text_en[:500],
        )
        for record in result["sources"]
    ]
    return ChatMessageResponse(**{**result, "sources": sources, "session_id": session.id, "message_id": reply.id})


@router.get("/sessions", response_model=list[ChatSessionOut])
def list_sessions(
    current_user: User = Depends(citizen_only),
    db: Session = Depends(get_db),
) -> list[ChatSession]:
    return list(
        db.scalars(
            select(ChatSession)
            .where(ChatSession.user_id == current_user.id)
            .order_by(ChatSession.updated_at.desc(), ChatSession.id.desc())
            .limit(50)
        ).all()
    )


@router.get("/sessions/{session_id}", response_model=ChatSessionDetail)
def get_session(
    session_id: int,
    current_user: User = Depends(citizen_only),
    db: Session = Depends(get_db),
) -> ChatSession:
    return _own_session(db, current_user, session_id)


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_session(
    session_id: int,
    current_user: User = Depends(citizen_only),
    db: Session = Depends(get_db),
) -> Response:
    db.delete(_own_session(db, current_user, session_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
