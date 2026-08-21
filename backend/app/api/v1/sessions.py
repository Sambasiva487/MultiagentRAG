"""Chat Session Routes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.logging import get_logger
from app.models import ChatMessage, ChatSession
from app.schemas import ChatMessageResponse, ChatSessionResponse, PaginationParams

router = APIRouter()
logger = get_logger(__name__)


@router.get(
    "/",
    response_model=list[ChatSessionResponse],
    summary="List Sessions",
    description="Get paginated list of chat sessions",
)
async def list_sessions(
    pagination: Annotated[PaginationParams, Depends()],
    db: AsyncSession = Depends(get_db_session),
) -> list[ChatSessionResponse]:
    """List chat sessions with pagination."""
    query = select(ChatSession).order_by(ChatSession.updated_at.desc())
    query = query.offset((pagination.page - 1) * pagination.page_size)
    query = query.limit(pagination.page_size)

    result = await db.execute(query)
    sessions = result.scalars().all()

    return [ChatSessionResponse.model_validate(s) for s in sessions]


@router.post(
    "/",
    response_model=ChatSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Session",
    description="Create a new chat session",
)
async def create_session(
    title: str = "New Chat",
    system_prompt: str | None = None,
    db: AsyncSession = Depends(get_db_session),
) -> ChatSessionResponse:
    """Create a new chat session."""
    session = ChatSession(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),  # In production, get from auth
        title=title,
        system_prompt=system_prompt,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    logger.info("Chat session created", session_id=session.id)
    return ChatSessionResponse.model_validate(session)


@router.get(
    "/{session_id}",
    response_model=ChatSessionResponse,
    summary="Get Session",
    description="Get a chat session by ID",
)
async def get_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> ChatSessionResponse:
    """Get a chat session."""
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    return ChatSessionResponse.model_validate(session)


@router.patch(
    "/{session_id}",
    response_model=ChatSessionResponse,
    summary="Update Session",
    description="Update a chat session",
)
async def update_session(
    session_id: uuid.UUID,
    title: str | None = None,
    system_prompt: str | None = None,
    db: AsyncSession = Depends(get_db_session),
) -> ChatSessionResponse:
    """Update a chat session."""
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    if title is not None:
        session.title = title
    if system_prompt is not None:
        session.system_prompt = system_prompt

    await db.commit()
    await db.refresh(session)

    return ChatSessionResponse.model_validate(session)


@router.delete(
    "/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Session",
    description="Delete a chat session and its messages",
)
async def delete_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> None:
    """Delete a chat session."""
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    await db.delete(session)
    await db.commit()

    logger.info("Chat session deleted", session_id=session_id)


@router.get(
    "/{session_id}/messages",
    response_model=list[ChatMessageResponse],
    summary="Get Session Messages",
    description="Get paginated messages for a chat session",
)
async def get_session_messages(
    session_id: uuid.UUID,
    pagination: Annotated[PaginationParams, Depends()],
    db: AsyncSession = Depends(get_db_session),
) -> list[ChatMessageResponse]:
    """Get messages for a session with pagination."""
    # Verify session exists
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    query = select(ChatMessage).where(ChatMessage.session_id == session_id)
    query = query.order_by(ChatMessage.created_at)

    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query) or 0

    query = query.offset((pagination.page - 1) * pagination.page_size)
    query = query.limit(pagination.page_size)

    result = await db.execute(query)
    messages = result.scalars().all()

    return [ChatMessageResponse.model_validate(m) for m in messages]


@router.post(
    "/{session_id}/messages",
    response_model=ChatMessageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add Message",
    description="Add a message to a chat session",
)
async def add_message(
    session_id: uuid.UUID,
    role: str,
    content: str,
    metadata: dict | None = None,
    db: AsyncSession = Depends(get_db_session),
) -> ChatMessageResponse:
    """Add a message to a session."""
    result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    session = result.scalar_one_or_none()

    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )

    message = ChatMessage(
        id=uuid.uuid4(),
        session_id=session_id,
        role=role,
        content=content,
        token_count=len(content) // 4,
        metadata=metadata or {},
    )

    db.add(message)
    await db.commit()
    await db.refresh(message)

    return ChatMessageResponse.model_validate(message)