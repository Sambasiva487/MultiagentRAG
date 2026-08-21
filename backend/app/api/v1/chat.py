"""Chat Routes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.logging import get_logger
from app.models import ChatMessage, ChatSession
from app.schemas import ChatMessageResponse, ChatRequest, ChatResponse, ChatSessionResponse
from app.services.rag import rag_service

router = APIRouter()
logger = get_logger(__name__)


@router.post(
    "/",
    response_model=ChatResponse,
    summary="Chat",
    description="Send a message and get a response (with optional RAG)",
)
async def chat(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ChatResponse:
    """Process a chat request."""
    session_id = request.session_id

    # Create or get session
    if session_id:
        result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
        session = result.scalar_one_or_none()
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Session not found",
            )
    else:
        session = ChatSession(
            id=uuid.uuid4(),
            user_id=uuid.uuid4(),  # In production, get from auth
            title=request.message[:50] + "..." if len(request.message) > 50 else request.message,
            system_prompt=request.system_prompt,
        )
        db.add(session)
        await db.commit()
        await db.refresh(session)
        session_id = session.id

    # Save user message
    user_message = ChatMessage(
        id=uuid.uuid4(),
        session_id=session_id,
        role="user",
        content=request.message,
        token_count=len(request.message) // 4,
    )
    db.add(user_message)

    # Get response
    if request.stream:
        # For streaming, return a streaming response
        # The actual streaming is handled by the /stream endpoint
        pass

    response = await rag_service.chat(request)

    # Update session ID if newly created
    if not request.session_id:
        response.session_id = session_id

    # Save assistant message
    assistant_message = ChatMessage(
        id=response.message.id,
        session_id=session_id,
        role="assistant",
        content=response.message.content,
        token_count=response.message.token_count,
        metadata=response.message.metadata,
    )
    db.add(assistant_message)
    await db.commit()

    return response


@router.post(
    "/stream",
    summary="Chat Stream",
    description="Stream chat response",
)
async def chat_stream(
    request: ChatRequest,
) -> StreamingResponse:
    """Stream chat response."""

    async def generate():
        async for chunk in rag_service.chat_stream(request):
            yield f"data: {chunk}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post(
    "/rag",
    summary="RAG Query",
    description="Execute a RAG query directly",
)
async def rag_query(
    request: ChatRequest,
) -> dict:
    """Execute a RAG query."""
    from app.schemas import RAGQueryRequest

    rag_request = RAGQueryRequest(
        query=request.message,
        top_k=request.top_k,
    )

    response = await rag_service.query(rag_request)
    return response.model_dump()


@router.post(
    "/agent",
    summary="Agent Execution",
    description="Execute multi-agent workflow for complex queries",
)
async def agent_execute(
    query: str,
    session_id: uuid.UUID | None = None,
    system_prompt: str | None = None,
    tools: list[str] | None = None,
) -> dict:
    """Execute multi-agent workflow."""
    result = await rag_service.execute_agent(
        query=query,
        session_id=session_id,
        system_prompt=system_prompt,
        available_tools=tools,
    )

    return {
        "answer": result.answer,
        "steps": [
            {
                "tool": step.tool,
                "input": step.input,
                "output": step.output,
                "tokens_used": step.tokens_used,
            }
            for step in result.steps
        ],
        "total_tokens": result.total_tokens,
        "iterations": result.iterations,
        "sources": result.sources,
    }


@router.get(
    "/sessions",
    response_model=list[ChatSessionResponse],
    summary="List Sessions",
    description="Get list of chat sessions",
)
async def list_sessions(
    db: AsyncSession = Depends(get_db_session),
) -> list[ChatSessionResponse]:
    """List chat sessions."""
    result = await db.execute(
        select(ChatSession).order_by(ChatSession.updated_at.desc()).limit(50)
    )
    sessions = result.scalars().all()
    return [ChatSessionResponse.model_validate(s) for s in sessions]


@router.post(
    "/sessions",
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
    return ChatSessionResponse.model_validate(session)


@router.get(
    "/sessions/{session_id}",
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


@router.get(
    "/sessions/{session_id}/messages",
    response_model=list[ChatMessageResponse],
    summary="Get Session Messages",
    description="Get messages for a chat session",
)
async def get_session_messages(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> list[ChatMessageResponse]:
    """Get messages for a session."""
    result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at)
    )
    messages = result.scalars().all()
    return [ChatMessageResponse.model_validate(m) for m in messages]


@router.delete(
    "/sessions/{session_id}",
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