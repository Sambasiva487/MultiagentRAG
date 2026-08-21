"""Document Management Routes."""

import os
import shutil
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db_session
from app.core.logging import get_logger
from app.models import Document, DocumentChunk, DocumentStatus
from app.schemas import (
    DocumentCreate,
    DocumentListResponse,
    DocumentResponse,
    DocumentUpdate,
    ErrorResponse,
    PaginationParams,
)
from app.services.document_processor import document_processor

router = APIRouter()
logger = get_logger(__name__)

# Upload directory
UPLOAD_DIR = Path(settings.chromadb_persist_directory).parent / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.post(
    "/",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload Document",
    description="Upload a document for processing and indexing",
)
async def upload_document(
    file: Annotated[UploadFile, File(...)],
    db: AsyncSession = Depends(get_db_session),
) -> DocumentResponse:
    """Upload and process a document."""
    # Validate file
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename is required",
        )

    extension = Path(file.filename).suffix.lower()
    if extension not in settings.supported_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type: {extension}",
        )

    # Save file temporarily
    file_id = uuid.uuid4()
    temp_path = UPLOAD_DIR / f"{file_id}{extension}"

    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Validate file size
        file_size = temp_path.stat().st_size
        max_size = settings.max_file_size_mb * 1024 * 1024
        if file_size > max_size:
            temp_path.unlink(missing_ok=True)
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File size exceeds {settings.max_file_size_mb}MB limit",
            )

        # Create document record
        document = Document(
            id=file_id,
            filename=temp_path.name,
            original_filename=file.filename,
            content_type=file.content_type or "application/octet-stream",
            file_size=file_size,
            file_extension=extension,
            status=DocumentStatus.PENDING,
        )

        db.add(document)
        await db.commit()
        await db.refresh(document)

        # Process document in background (in production, use Celery)
        try:
            document.status = DocumentStatus.PROCESSING
            await db.commit()

            await document_processor.process_document(document, temp_path)
            await db.commit()
            await db.refresh(document)
        except Exception as e:
            logger.error("Document processing failed", document_id=document.id, error=str(e))
            # Document status already set to FAILED in processor

        return DocumentResponse.model_validate(document)

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Document upload failed", error=str(e))
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload document",
        )


@router.get(
    "/",
    response_model=DocumentListResponse,
    summary="List Documents",
    description="Get paginated list of documents",
)
async def list_documents(
    pagination: Annotated[PaginationParams, Depends()],
    status_filter: DocumentStatus | None = Query(None, alias="status"),
    db: AsyncSession = Depends(get_db_session),
) -> DocumentListResponse:
    """List documents with pagination and filtering."""
    query = select(Document)

    if status_filter:
        query = query.where(Document.status == status_filter)

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query) or 0

    # Apply pagination
    query = query.order_by(Document.created_at.desc())
    query = query.offset((pagination.page - 1) * pagination.page_size)
    query = query.limit(pagination.page_size)

    result = await db.execute(query)
    documents = result.scalars().all()

    total_pages = (total + pagination.page_size - 1) // pagination.page_size

    return DocumentListResponse(
        items=[DocumentResponse.model_validate(doc) for doc in documents],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages,
    )


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
    summary="Get Document",
    description="Get document by ID",
)
async def get_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> DocumentResponse:
    """Get a document by ID."""
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    return DocumentResponse.model_validate(document)


@router.patch(
    "/{document_id}",
    response_model=DocumentResponse,
    summary="Update Document",
    description="Update document metadata",
)
async def update_document(
    document_id: uuid.UUID,
    update_data: DocumentUpdate,
    db: AsyncSession = Depends(get_db_session),
) -> DocumentResponse:
    """Update document metadata."""
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    update_dict = update_data.model_dump(exclude_unset=True)
    for field, value in update_dict.items():
        setattr(document, field, value)

    await db.commit()
    await db.refresh(document)

    return DocumentResponse.model_validate(document)


@router.delete(
    "/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Document",
    description="Delete a document and its chunks",
)
async def delete_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> None:
    """Delete a document."""
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    # Delete from vector DB
    # Note: In production, get chunk IDs from database first
    # await vector_db_service.delete_documents(chunk_ids)

    # Delete file
    file_path = UPLOAD_DIR / document.filename
    if file_path.exists():
        file_path.unlink(missing_ok=True)

    # Delete from database (cascades to chunks)
    await db.delete(document)
    await db.commit()

    logger.info("Document deleted", document_id=document_id)


@router.get(
    "/{document_id}/chunks",
    summary="Get Document Chunks",
    description="Get all chunks for a document",
)
async def get_document_chunks(
    document_id: uuid.UUID,
    pagination: Annotated[PaginationParams, Depends()],
    db: AsyncSession = Depends(get_db_session),
) -> dict:
    """Get document chunks with pagination."""
    # Verify document exists
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    # Get chunks
    query = select(DocumentChunk).where(DocumentChunk.document_id == document_id)
    query = query.order_by(DocumentChunk.chunk_index)

    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query) or 0

    query = query.offset((pagination.page - 1) * pagination.page_size)
    query = query.limit(pagination.page_size)

    result = await db.execute(query)
    chunks = result.scalars().all()

    total_pages = (total + pagination.page_size - 1) // pagination.page_size

    return {
        "items": [
            {
                "id": chunk.id,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "token_count": chunk.token_count,
                "metadata": chunk.metadata,
                "created_at": chunk.created_at,
            }
            for chunk in chunks
        ],
        "total": total,
        "page": pagination.page,
        "page_size": pagination.page_size,
        "total_pages": total_pages,
    }


@router.post(
    "/{document_id}/reprocess",
    response_model=DocumentResponse,
    summary="Reprocess Document",
    description="Reprocess a document (re-chunk and re-embed)",
)
async def reprocess_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),
) -> DocumentResponse:
    """Reprocess a document."""
    result = await db.execute(select(Document).where(Document.id == document_id))
    document = result.scalar_one_or_none()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found",
        )

    file_path = UPLOAD_DIR / document.filename
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Original file not found",
        )

    # Reset status and reprocess
    document.status = DocumentStatus.PENDING
    document.chunk_count = 0
    document.total_tokens = 0
    document.error_message = None
    await db.commit()

    try:
        document.status = DocumentStatus.PROCESSING
        await db.commit()

        await document_processor.process_document(document, file_path)
        await db.commit()
        await db.refresh(document)
    except Exception as e:
        logger.error("Document reprocessing failed", document_id=document.id, error=str(e))

    return DocumentResponse.model_validate(document)