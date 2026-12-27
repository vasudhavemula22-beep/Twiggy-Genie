"""Genie AI streaming chat endpoints (SSE over POST + session history)."""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.agent.genie_agent import run_genie_turn
from app.api.deps import get_current_token, get_current_user
from app.config import get_settings
from app.database import get_db
from app.models.tables import ConversationMessage, ConversationSession, User
from app.schemas.agent import ChatRequest
from app.simulator.order_simulator import format_sse

router = APIRouter(prefix="/api/agent", tags=["Genie Agent"])


@router.get("/status")
def agent_status():
    settings = get_settings()
    return {
        "gemini_configured": settings.has_gemini_key,
        "model": settings.gemini_model,
        "mcp_endpoint": settings.mcp_server_url,
    }


@router.get("/sessions")
def list_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sessions = (
        db.query(ConversationSession)
        .filter(ConversationSession.user_id == user.id)
        .order_by(ConversationSession.updated_at.desc())
        .limit(20)
        .all()
    )
    return {
        "sessions": [
            {
                "id": s.id,
                "title": s.title,
                "created_at": s.created_at.isoformat(),
                "updated_at": s.updated_at.isoformat(),
            }
            for s in sessions
        ]
    }


@router.get("/sessions/{session_id}/messages")
def get_session_messages(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = (
        db.query(ConversationSession)
        .filter(ConversationSession.id == session_id, ConversationSession.user_id == user.id)
        .first()
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Conversation session not found.")
    msgs = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.session_id == session.id)
        .order_by(ConversationMessage.created_at.asc())
        .all()
    )
    return {
        "session_id": session.id,
        "title": session.title,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "tool_traces": m.tool_traces or [],
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
    }


@router.post("/chat/stream")
async def chat_stream(
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    token: str = Depends(get_current_token),
    db: Session = Depends(get_db),
):
    async def event_generator():
        async for evt in run_genie_turn(
            db=db,
            user=user,
            bearer_token=token,
            user_message=payload.message,
            session_id=payload.session_id,
            language=payload.language,
        ):
            yield format_sse(evt["event"], evt["data"])

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
