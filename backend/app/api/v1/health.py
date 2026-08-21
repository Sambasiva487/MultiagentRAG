"""Health Check Routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db_session
from app.core.redis import get_redis
from app.core.logging import get_logger
from app.schemas import HealthCheckResponse
from app.services.vector_db import vector_db_service

router = APIRouter()
logger = get_logger(__name__)


@router.get(
    "/health",
    response_model=HealthCheckResponse,
    summary="Health Check",
    description="Check the health of the application and its dependencies",
)
async def health_check(
    db: AsyncSession = Depends(get_db_session),
    redis = Depends(get_redis),
) -> HealthCheckResponse:
    """Comprehensive health check endpoint."""
    checks = {}

    # Database check
    try:
        await db.execute(text("SELECT 1"))
        checks["database"] = True
    except Exception as e:
        logger.error("Database health check failed", error=str(e))
        checks["database"] = False

    # Redis check
    try:
        await redis.ping()
        checks["redis"] = True
    except Exception as e:
        logger.error("Redis health check failed", error=str(e))
        checks["redis"] = False

    # Vector DB check
    try:
        checks["vector_db"] = await vector_db_service.health_check()
    except Exception as e:
        logger.error("Vector DB health check failed", error=str(e))
        checks["vector_db"] = False

    # Overall status
    all_healthy = all(checks.values())
    status_str = "healthy" if all_healthy else "degraded"

    if not all_healthy:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="One or more health checks failed",
        )

    return HealthCheckResponse(
        status=status_str,
        version=settings.app_version,
        environment=settings.environment,
        checks=checks,
    )


@router.get(
    "/health/live",
    summary="Liveness Probe",
    description="Kubernetes liveness probe endpoint",
)
async def liveness() -> dict[str, str]:
    """Simple liveness check."""
    return {"status": "alive"}


@router.get(
    "/health/ready",
    summary="Readiness Probe",
    description="Kubernetes readiness probe endpoint",
)
async def readiness(
    db: AsyncSession = Depends(get_db_session),
    redis = Depends(get_redis),
) -> dict[str, str]:
    """Readiness check - verifies all dependencies are ready."""
    try:
        await db.execute(text("SELECT 1"))
        await redis.ping()
        await vector_db_service.health_check()
        return {"status": "ready"}
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service not ready",
        )