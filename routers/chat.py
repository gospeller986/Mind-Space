import json
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from agent.agent import run_agent, stream_agent
from database import get_db
from dependencies import get_current_user
from models import ChatSession, Message, User
from schemas import (
    SendMessageRequest,
    SendMessageResponse,
    SessionDetailResponse,
    SessionResponse,
)

router = APIRouter()


def _session_title_from(content: str) -> str:
    """Derive a session title from the first user message."""
    title = content.strip()
    return title[:60] + "…" if len(title) > 60 else title


@router.post("/session", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    session = ChatSession(user_id=current_user.id, title="New conversation")
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


@router.get("/sessions", response_model=List[SessionResponse])
async def list_sessions(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc())
    )
    return result.scalars().all()


@router.get("/session/{session_id}", response_model=SessionDetailResponse)
async def get_session(
    session_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
        .options(selectinload(ChatSession.messages))
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    return session


@router.post("/session/{session_id}/message", response_model=SendMessageResponse)
async def send_message(
    session_id: int,
    body: SendMessageRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Verify session ownership
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
        .options(selectinload(ChatSession.messages))
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    # Auto-title from first message
    if session.title == "New conversation" and not session.messages:
        session.title = _session_title_from(body.content)

    # Persist user message
    user_msg = Message(session_id=session_id, role="user", content=body.content)
    db.add(user_msg)
    await db.flush()  # get user_msg.id without committing

    # Build history for agent context (last 20 messages)
    history = [
        {"role": m.role, "content": m.content}
        for m in sorted(session.messages, key=lambda m: m.created_at)[-20:]
    ]

    # Run agent (Phase 4 will plug in the real LLM here)
    agent_result = await run_agent(body.content, history)

    # Persist assistant reply
    assistant_msg = Message(
        session_id=session_id,
        role="assistant",
        content=agent_result["reply"],
    )
    db.add(assistant_msg)
    await db.commit()
    await db.refresh(user_msg)
    await db.refresh(assistant_msg)

    return SendMessageResponse(
        user_message=user_msg,
        assistant_reply=assistant_msg,
        crisis_level=agent_result["crisis_level"],
    )


@router.post("/session/{session_id}/message/stream")
async def stream_message(
    session_id: int,
    body: SendMessageRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
        .options(selectinload(ChatSession.messages))
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    if session.title == "New conversation" and not session.messages:
        session.title = _session_title_from(body.content)

    user_msg = Message(session_id=session_id, role="user", content=body.content)
    db.add(user_msg)
    await db.flush()
    await db.refresh(user_msg)

    history = [
        {"role": m.role, "content": m.content}
        for m in sorted(session.messages, key=lambda m: m.created_at)[-20:]
    ]

    async def generate():
        full_reply = ""
        crisis_level = "none"

        async for event in stream_agent(body.content, history):
            if event["type"] == "done":
                full_reply = event.pop("full_reply", "")
                crisis_level = event["crisis_level"]
            yield f"data: {json.dumps(event)}\n\n"

        assistant_msg = Message(session_id=session_id, role="assistant", content=full_reply)
        db.add(assistant_msg)
        await db.commit()
        await db.refresh(assistant_msg)
        await db.refresh(user_msg)

        saved = {
            "type": "saved",
            "crisis_level": crisis_level,
            "user_message": {
                "id": user_msg.id,
                "session_id": user_msg.session_id,
                "role": user_msg.role,
                "content": user_msg.content,
                "created_at": user_msg.created_at.isoformat(),
            },
            "assistant_message": {
                "id": assistant_msg.id,
                "session_id": assistant_msg.session_id,
                "role": assistant_msg.role,
                "content": assistant_msg.content,
                "created_at": assistant_msg.created_at.isoformat(),
            },
        }
        yield f"data: {json.dumps(saved)}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.delete("/session/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.id == session_id, ChatSession.user_id == current_user.id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    await db.delete(session)
    await db.commit()
