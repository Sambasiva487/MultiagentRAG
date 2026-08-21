"""Document Processing Service."""

import hashlib
import uuid
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger
from app.core.monitoring import (
    document_ingestion_total,
    document_ingestion_duration_seconds,
)
from app.models import Document, DocumentChunk, DocumentStatus
from app.services.vector_db import vector_db_service

logger = get_logger(__name__)


class DocumentProcessor:
    """Service for processing and chunking documents."""

    def __init__(self) -> None:
        self._chunk_size = settings.chunk_size
        self._chunk_overlap = settings.chunk_overlap

    async def process_document(
        self,
        document: Document,
        file_path: Path,
    ) -> tuple[int, int]:
        """
        Process a document: extract text, chunk, generate embeddings, store in vector DB.
        Returns (chunk_count, total_tokens).
        """
        with document_ingestion_duration_seconds.labels(
            file_type=document.file_extension
        ).time():
            try:
                # Extract text based on file type
                text = await self._extract_text(file_path, document.file_extension)

                if not text.strip():
                    raise ValueError("No text content extracted from document")

                # Chunk the text
                chunks = self._chunk_text(text)

                # Generate embeddings and store in vector DB
                chunk_ids = []
                total_tokens = 0

                for i, chunk in enumerate(chunks):
                    token_count = self._estimate_tokens(chunk)
                    total_tokens += token_count

                    chunk_id = str(uuid.uuid4())
                    chunk_ids.append(chunk_id)

                    # Store chunk in database
                    db_chunk = DocumentChunk(
                        id=uuid.UUID(chunk_id),
                        document_id=document.id,
                        chunk_index=i,
                        content=chunk,
                        token_count=token_count,
                        metadata={
                            "file_type": document.file_extension,
                            "source_filename": document.original_filename,
                        },
                    )

                    # Store in vector DB
                    await vector_db_service.add_documents(
                        documents=[chunk],
                        metadatas=[{
                            "document_id": str(document.id),
                            "chunk_index": i,
                            "filename": document.original_filename,
                            "file_type": document.file_extension,
                            **db_chunk.metadata,
                        }],
                        ids=[chunk_id],
                    )

                # Update document status
                document.chunk_count = len(chunks)
                document.total_tokens = total_tokens
                document.status = DocumentStatus.COMPLETED

                document_ingestion_total.labels(
                    status="success",
                    file_type=document.file_extension,
                ).inc()

                logger.info(
                    "Document processed successfully",
                    document_id=document.id,
                    chunks=len(chunks),
                    tokens=total_tokens,
                )

                return len(chunks), total_tokens

            except Exception as e:
                document_ingestion_total.labels(
                    status="error",
                    file_type=document.file_extension,
                ).inc()

                document.status = DocumentStatus.FAILED
                document.error_message = str(e)

                logger.error(
                    "Document processing failed",
                    document_id=document.id,
                    error=str(e),
                )
                raise

    async def _extract_text(self, file_path: Path, extension: str) -> str:
        """Extract text from various file types."""
        extractors = {
            ".pdf": self._extract_pdf,
            ".txt": self._extract_text_file,
            ".md": self._extract_text_file,
            ".docx": self._extract_docx,
            ".html": self._extract_html,
            ".json": self._extract_json,
        }

        extractor = extractors.get(extension.lower())
        if not extractor:
            raise ValueError(f"Unsupported file type: {extension}")

        return await extractor(file_path)

    async def _extract_pdf(self, file_path: Path) -> str:
        """Extract text from PDF."""
        try:
            import pypdf

            text_parts = []
            with open(file_path, "rb") as f:
                reader = pypdf.PdfReader(f)
                for page in reader.pages:
                    text = page.extract_text()
                    if text:
                        text_parts.append(text)
            return "\n\n".join(text_parts)
        except ImportError:
            logger.warning("pypdf not installed, using fallback")
            return await self._extract_text_file(file_path)

    async def _extract_text_file(self, file_path: Path) -> str:
        """Extract text from plain text files."""
        return file_path.read_text(encoding="utf-8", errors="ignore")

    async def _extract_docx(self, file_path: Path) -> str:
        """Extract text from DOCX."""
        try:
            import docx

            doc = docx.Document(file_path)
            text_parts = []
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)
            return "\n\n".join(text_parts)
        except ImportError:
            logger.warning("python-docx not installed")
            return ""

    async def _extract_html(self, file_path: Path) -> str:
        """Extract text from HTML."""
        try:
            from bs4 import BeautifulSoup

            html = file_path.read_text(encoding="utf-8", errors="ignore")
            soup = BeautifulSoup(html, "html.parser")
            return soup.get_text(separator="\n\n", strip=True)
        except ImportError:
            logger.warning("beautifulsoup4 not installed")
            return file_path.read_text(encoding="utf-8", errors="ignore")

    async def _extract_json(self, file_path: Path) -> str:
        """Extract text from JSON."""
        import json

        data = json.loads(file_path.read_text(encoding="utf-8"))

        def flatten(obj: Any, prefix: str = "") -> list[str]:
            if isinstance(obj, dict):
                result = []
                for k, v in obj.items():
                    new_prefix = f"{prefix}{k}: " if prefix else f"{k}: "
                    result.extend(flatten(v, new_prefix))
                return result
            elif isinstance(obj, list):
                result = []
                for i, v in enumerate(obj):
                    result.extend(flatten(v, f"{prefix}[{i}]: "))
                return result
            else:
                return [f"{prefix}{obj}"]

        return "\n".join(flatten(data))

    def _chunk_text(self, text: str) -> list[str]:
        """Split text into overlapping chunks."""
        if len(text) <= self._chunk_size:
            return [text]

        chunks = []
        start = 0

        while start < len(text):
            end = start + self._chunk_size

            # Try to break at a sentence boundary
            if end < len(text):
                # Look for sentence endings
                for punct in [". ", "! ", "? ", "\n\n"]:
                    last_punct = text.rfind(punct, start, end)
                    if last_punct != -1:
                        end = last_punct + len(punct)
                        break

            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)

            start = end - self._chunk_overlap
            if start >= len(text):
                break

        return chunks

    def _estimate_tokens(self, text: str) -> int:
        """Rough token estimation."""
        return len(text) // 4

    def compute_file_hash(self, file_path: Path) -> str:
        """Compute SHA256 hash of file."""
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    def validate_file(self, file_path: Path, extension: str) -> tuple[bool, str | None]:
        """Validate file before processing."""
        # Check file size
        file_size = file_path.stat().st_size
        max_size = settings.max_file_size_mb * 1024 * 1024
        if file_size > max_size:
            return False, f"File size exceeds {settings.max_file_size_mb}MB limit"

        # Check extension
        if extension.lower() not in settings.supported_extensions:
            return False, f"Unsupported file type: {extension}"

        return True, None


document_processor = DocumentProcessor()