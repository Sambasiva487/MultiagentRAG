"""Vector Database Service using ChromaDB."""

import uuid
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.core.config import settings
from app.core.logging import get_logger
from app.core.monitoring import (
    vector_db_operations_total,
    vector_db_operation_duration_seconds,
)
from app.services.llm import get_llm_provider

logger = get_logger(__name__)


class VectorDBService:
    """Service for managing vector database operations."""

    def __init__(self) -> None:
        self._client: chromadb.AsyncHttpClient | None = None
        self._collection: chromadb.Collection | None = None
        self._llm_provider = get_llm_provider()

    async def initialize(self) -> None:
        """Initialize ChromaDB client and collection."""
        if self._client is not None:
            return

        self._client = chromadb.AsyncHttpClient(
            host=settings.chromadb_host,
            port=settings.chromadb_port,
            settings=ChromaSettings(
                anonymized_telemetry=False,
                allow_reset=True,
            ),
        )

        self._collection = await self._client.get_or_create_collection(
            name=settings.chromadb_collection_name,
            metadata={"hnsw:space": "cosine"},
        )

        logger.info(
            "Vector database initialized",
            host=settings.chromadb_host,
            port=settings.chromadb_port,
            collection=settings.chromadb_collection_name,
        )

    @property
    def collection(self) -> chromadb.Collection:
        """Get the ChromaDB collection."""
        if self._collection is None:
            raise RuntimeError("Vector database not initialized. Call initialize() first.")
        return self._collection

    async def health_check(self) -> bool:
        """Check vector database connectivity."""
        try:
            await self._client.heartbeat()
            return True
        except Exception as e:
            logger.error("Vector database health check failed", error=str(e))
            return False

    async def add_documents(
        self,
        documents: list[str],
        metadatas: list[dict[str, Any]] | None = None,
        ids: list[str] | None = None,
    ) -> list[str]:
        """Add documents to the vector database."""
        if ids is None:
            ids = [str(uuid.uuid4()) for _ in documents]

        if metadatas is None:
            metadatas = [{} for _ in documents]

        with vector_db_operation_duration_seconds.labels(operation="add").time():
            try:
                # Generate embeddings
                embedding_response = await self._llm_provider.embed(documents)
                embeddings = embedding_response.embeddings

                await self.collection.add(
                    documents=documents,
                    embeddings=embeddings,
                    metadatas=metadatas,
                    ids=ids,
                )

                vector_db_operations_total.labels(operation="add", status="success").inc(len(documents))
                logger.info("Documents added to vector database", count=len(documents))
                return ids
            except Exception as e:
                vector_db_operations_total.labels(operation="add", status="error").inc(len(documents))
                logger.error("Failed to add documents to vector database", error=str(e))
                raise

    async def search(
        self,
        query: str,
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
        similarity_threshold: float = 0.7,
    ) -> list[dict[str, Any]]:
        """Search for similar documents."""
        with vector_db_operation_duration_seconds.labels(operation="search").time():
            try:
                # Generate query embedding
                embedding_response = await self._llm_provider.embed([query])
                query_embedding = embedding_response.embeddings[0]

                # Build where clause for filters
                where = filters or {}

                results = await self.collection.query(
                    query_embeddings=[query_embedding],
                    n_results=top_k,
                    where=where if where else None,
                    include=["documents", "metadatas", "distances"],
                )

                # Process results
                formatted_results = []
                if results["documents"] and results["documents"][0]:
                    for i, doc in enumerate(results["documents"][0]):
                        distance = results["distances"][0][i]
                        similarity = 1 - distance

                        if similarity >= similarity_threshold:
                            formatted_results.append({
                                "id": results["ids"][0][i],
                                "content": doc,
                                "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                                "similarity": similarity,
                                "distance": distance,
                            })

                vector_db_operations_total.labels(operation="search", status="success").inc()
                logger.debug("Vector search completed", query=query, results=len(formatted_results))
                return formatted_results
            except Exception as e:
                vector_db_operations_total.labels(operation="search", status="error").inc()
                logger.error("Vector search failed", error=str(e))
                raise

    async def delete_documents(self, ids: list[str]) -> None:
        """Delete documents from the vector database."""
        with vector_db_operation_duration_seconds.labels(operation="delete").time():
            try:
                await self.collection.delete(ids=ids)
                vector_db_operations_total.labels(operation="delete", status="success").inc(len(ids))
                logger.info("Documents deleted from vector database", count=len(ids))
            except Exception as e:
                vector_db_operations_total.labels(operation="delete", status="error").inc(len(ids))
                logger.error("Failed to delete documents from vector database", error=str(e))
                raise

    async def get_document(self, doc_id: str) -> dict[str, Any] | None:
        """Get a document by ID."""
        with vector_db_operation_duration_seconds.labels(operation="get").time():
            try:
                results = await self.collection.get(
                    ids=[doc_id],
                    include=["documents", "metadatas", "embeddings"],
                )

                if results["documents"]:
                    return {
                        "id": results["ids"][0],
                        "content": results["documents"][0],
                        "metadata": results["metadatas"][0] if results["metadatas"] else {},
                        "embedding": results["embeddings"][0] if results["embeddings"] else None,
                    }
                return None
            except Exception as e:
                vector_db_operations_total.labels(operation="get", status="error").inc()
                logger.error("Failed to get document", error=str(e))
                raise

    async def update_document(
        self,
        doc_id: str,
        document: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Update a document in the vector database."""
        with vector_db_operation_duration_seconds.labels(operation="update").time():
            try:
                update_data: dict[str, Any] = {"ids": [doc_id]}

                if document is not None:
                    embedding_response = await self._llm_provider.embed([document])
                    update_data["documents"] = [document]
                    update_data["embeddings"] = embedding_response.embeddings

                if metadata is not None:
                    update_data["metadatas"] = [metadata]

                await self.collection.update(**update_data)
                vector_db_operations_total.labels(operation="update", status="success").inc()
                logger.info("Document updated in vector database", doc_id=doc_id)
            except Exception as e:
                vector_db_operations_total.labels(operation="update", status="error").inc()
                logger.error("Failed to update document", error=str(e))
                raise

    async def get_collection_stats(self) -> dict[str, Any]:
        """Get collection statistics."""
        with vector_db_operation_duration_seconds.labels(operation="stats").time():
            try:
                count = await self.collection.count()
                return {
                    "collection_name": settings.chromadb_collection_name,
                    "document_count": count,
                }
            except Exception as e:
                logger.error("Failed to get collection stats", error=str(e))
                raise

    async def reset_collection(self) -> None:
        """Reset the collection (delete all documents)."""
        with vector_db_operation_duration_seconds.labels(operation="reset").time():
            try:
                await self._client.delete_collection(settings.chromadb_collection_name)
                self._collection = await self._client.get_or_create_collection(
                    name=settings.chromadb_collection_name,
                    metadata={"hnsw:space": "cosine"},
                )
                vector_db_operations_total.labels(operation="reset", status="success").inc()
                logger.warning("Vector database collection reset")
            except Exception as e:
                vector_db_operations_total.labels(operation="reset", status="error").inc()
                logger.error("Failed to reset collection", error=str(e))
                raise


vector_db_service = VectorDBService()