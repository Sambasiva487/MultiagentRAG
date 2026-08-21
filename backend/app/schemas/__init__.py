"""Pydantic Schemas for API."""

from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field, EmailStr, ConfigDict


class DocumentStatus(str, Enum):
    """Document processing status."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    DELETED = "deleted"


class DocumentBase(BaseModel):
    """Base document schema."""
    filename: str = Field(..., max_length=255)
    content_type: str = Field(..., max_length=100)
    file_size: int = Field(..., gt=0)
    file_extension: str = Field(..., max_length=10)


class DocumentCreate(DocumentBase):
    """Schema for creating a document."""
    metadata: dict[str, Any] = Field(default_factory=dict)


class DocumentUpdate(BaseModel):
    """Schema for updating a document."""
    metadata: dict[str, Any] | None = None
    status: DocumentStatus | None = None
    error_message: str | None = None


class DocumentResponse(DocumentBase):
    """Schema for document response."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    original_filename: str
    status: DocumentStatus
    chunk_count: int
    total_tokens: int
    metadata: dict[str, Any]
    error_message: str | None
    uploaded_by: UUID | None
    created_at: datetime
    updated_at: datetime
    processed_at: datetime | None


class DocumentListResponse(BaseModel):
    """Schema for paginated document list."""
    items: list[DocumentResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class DocumentChunkBase(BaseModel):
    """Base document chunk schema."""
    chunk_index: int = Field(..., ge=0)
    content: str = Field(..., min_length=1)
    token_count: int = Field(..., ge=0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DocumentChunkResponse(DocumentChunkBase):
    """Schema for document chunk response."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    embedding: list[float] | None
    created_at: datetime


class UserBase(BaseModel):
    """Base user schema."""
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=100)
    full_name: str | None = Field(None, max_length=255)


class UserCreate(UserBase):
    """Schema for creating a user."""
    password: str = Field(..., min_length=8, max_length=100)


class UserUpdate(BaseModel):
    """Schema for updating a user."""
    email: EmailStr | None = None
    full_name: str | None = Field(None, max_length=255)
    is_active: bool | None = None


class UserResponse(UserBase):
    """Schema for user response."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    is_active: bool
    is_superuser: bool
    last_login: datetime | None
    created_at: datetime
    updated_at: datetime


class Token(BaseModel):
    """Token schema."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    """Token data schema."""
    sub: str | None = None
    user_id: UUID | None = None
    scopes: list[str] = []


class ChatSessionBase(BaseModel):
    """Base chat session schema."""
    title: str = Field(..., min_length=1, max_length=255)
    system_prompt: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatSessionCreate(ChatSessionBase):
    """Schema for creating a chat session."""
    pass


class ChatSessionUpdate(BaseModel):
    """Schema for updating a chat session."""
    title: str | None = Field(None, min_length=1, max_length=255)
    system_prompt: str | None = None
    metadata: dict[str, Any] | None = None


class ChatSessionResponse(ChatSessionBase):
    """Schema for chat session response."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    created_at: datetime
    updated_at: datetime


class ChatMessageBase(BaseModel):
    """Base chat message schema."""
    role: str = Field(..., pattern="^(user|assistant|system)$")
    content: str = Field(..., min_length=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatMessageCreate(ChatMessageBase):
    """Schema for creating a chat message."""
    pass


class ChatMessageResponse(ChatMessageBase):
    """Schema for chat message response."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    token_count: int
    created_at: datetime


class ChatRequest(BaseModel):
    """Schema for chat request."""
    message: str = Field(..., min_length=1, max_length=10000)
    session_id: UUID | None = None
    system_prompt: str | None = None
    use_rag: bool = True
    top_k: int = Field(default=5, ge=1, le=20)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2000, ge=1, le=8000)
    stream: bool = False


class ChatResponse(BaseModel):
    """Schema for chat response."""
    message: ChatMessageResponse
    session_id: UUID
    sources: list[DocumentChunkResponse] = []


class RAGQueryRequest(BaseModel):
    """Schema for RAG query request."""
    query: str = Field(..., min_length=1, max_length=5000)
    top_k: int = Field(default=5, ge=1, le=20)
    similarity_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    filters: dict[str, Any] = Field(default_factory=dict)
    enable_reranking: bool = True


class RAGQueryResponse(BaseModel):
    """Schema for RAG query response."""
    answer: str
    sources: list[DocumentChunkResponse]
    confidence: float
    tokens_used: int
    duration_ms: int


class HealthCheckResponse(BaseModel):
    """Schema for health check response."""
    status: str
    version: str
    environment: str
    checks: dict[str, bool]


class ErrorResponse(BaseModel):
    """Schema for error response."""
    error: str
    message: str
    details: dict[str, Any] | None = None


class PaginationParams(BaseModel):
    """Pagination parameters."""
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)