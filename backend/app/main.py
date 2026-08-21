"""Main FastAPI Application."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import api_router
from app.core.config import settings
from app.core.database import db_manager
from app.core.logging import setup_logging, get_logger
from app.core.monitoring import setup_monitoring
from app.core.redis import redis_manager
from app.core.celery import celery_app
from app.services.vector_db import vector_db_service

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting application", version=settings.app_version, environment=settings.environment)

    setup_logging()

    # Initialize database
    db_manager.initialize()
    logger.info("Database initialized")

    # Initialize Redis
    redis_manager.initialize()
    logger.info("Redis initialized")

    # Initialize vector database
    await vector_db_service.initialize()
    logger.info("Vector database initialized")

    # Setup monitoring
    setup_monitoring(app)
    logger.info("Monitoring configured")

    # Run database migrations (in production, use Alembic separately)
    # await run_migrations()

    logger.info("Application startup complete")

    yield

    # Shutdown
    logger.info("Shutting down application")

    await db_manager.close()
    await redis_manager.close()

    logger.info("Application shutdown complete")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Production-ready Multi-Agent RAG System with FastAPI, ChromaDB, and Ollama/OpenAI",
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
        openapi_url="/openapi.json" if settings.debug else None,
        lifespan=lifespan,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=settings.cors_allow_methods,
        allow_headers=settings.cors_allow_headers,
    )

    # Include API router
    app.include_router(api_router, prefix=settings.api_prefix)

    # Global exception handler
    @app.exception_handler(Exception)
    async def global_exception_handler(request, exc):
        logger.error(
            "Unhandled exception",
            path=request.url.path,
            method=request.method,
            error=str(exc),
            exc_info=True,
        )
        return JSONResponse(
            status_code=500,
            content={"error": "Internal Server Error", "message": "An unexpected error occurred"},
        )

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        workers=settings.workers,
        reload=settings.debug,
        log_config=None,  # Use our custom logging
    )