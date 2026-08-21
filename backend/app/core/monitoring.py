"""Monitoring and Observability Configuration."""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, Response
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from prometheus_client.openmetrics.exposition import generate_latest as generate_latest_openmetrics
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource, SERVICE_NAME

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Prometheus Metrics
http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status_code"],
)

http_request_duration_seconds = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "endpoint"],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
)

http_request_size_bytes = Histogram(
    "http_request_size_bytes",
    "HTTP request size in bytes",
    ["method", "endpoint"],
)

http_response_size_bytes = Histogram(
    "http_response_size_bytes",
    "HTTP response size in bytes",
    ["method", "endpoint"],
)

active_connections = Gauge(
    "active_connections",
    "Number of active connections",
)

rag_queries_total = Counter(
    "rag_queries_total",
    "Total RAG queries",
    ["status"],
)

rag_query_duration_seconds = Histogram(
    "rag_query_duration_seconds",
    "RAG query duration in seconds",
    buckets=[0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0],
)

rag_retrieval_duration_seconds = Histogram(
    "rag_retrieval_duration_seconds",
    "RAG retrieval duration in seconds",
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0],
)

rag_generation_duration_seconds = Histogram(
    "rag_generation_duration_seconds",
    "RAG generation duration in seconds",
    buckets=[0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0],
)

document_ingestion_total = Counter(
    "document_ingestion_total",
    "Total documents ingested",
    ["status", "file_type"],
)

document_ingestion_duration_seconds = Histogram(
    "document_ingestion_duration_seconds",
    "Document ingestion duration in seconds",
    ["file_type"],
    buckets=[1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0],
)

vector_db_operations_total = Counter(
    "vector_db_operations_total",
    "Total vector database operations",
    ["operation", "status"],
)

vector_db_operation_duration_seconds = Histogram(
    "vector_db_operation_duration_seconds",
    "Vector database operation duration in seconds",
    ["operation"],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0],
)

llm_tokens_used = Counter(
    "llm_tokens_used_total",
    "Total LLM tokens used",
    ["model", "type"],
)

llm_request_duration_seconds = Histogram(
    "llm_request_duration_seconds",
    "LLM request duration in seconds",
    ["model"],
    buckets=[0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0],
)

agent_iterations = Histogram(
    "agent_iterations",
    "Number of agent iterations per query",
    buckets=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
)

agent_errors_total = Counter(
    "agent_errors_total",
    "Total agent errors",
    ["agent_type", "error_type"],
)

celery_tasks_total = Counter(
    "celery_tasks_total",
    "Total Celery tasks",
    ["task_name", "status"],
)

celery_task_duration_seconds = Histogram(
    "celery_task_duration_seconds",
    "Celery task duration in seconds",
    ["task_name"],
    buckets=[1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0, 600.0],
)

database_connections_active = Gauge(
    "database_connections_active",
    "Active database connections",
)

redis_connections_active = Gauge(
    "redis_connections_active",
    "Active Redis connections",
)


def setup_monitoring(app: FastAPI) -> None:
    """Setup monitoring for the FastAPI application."""
    if settings.prometheus_enabled:
        setup_prometheus_metrics(app)

    if settings.otel_enabled:
        setup_opentelemetry(app)


def setup_prometheus_metrics(app: FastAPI) -> None:
    """Setup Prometheus metrics endpoint."""

    @app.middleware("http")
    async def prometheus_middleware(request: Request, call_next):
        active_connections.inc()
        try:
            response = await call_next(request)
            return response
        finally:
            active_connections.dec()

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        return Response(
            content=generate_latest(),
            media_type=CONTENT_TYPE_LATEST,
        )

    @app.get("/metrics/openmetrics", include_in_schema=False)
    async def metrics_openmetrics() -> Response:
        return Response(
            content=generate_latest_openmetrics(),
            media_type="application/openmetrics-text; version=1.0.0; charset=utf-8",
        )

    logger.info("Prometheus metrics enabled")


def setup_opentelemetry(app: FastAPI) -> None:
    """Setup OpenTelemetry tracing."""
    resource = Resource(attributes={
        SERVICE_NAME: settings.otel_service_name,
    })

    provider = TracerProvider(resource=resource)
    processor = BatchSpanProcessor(
        OTLPSpanExporter(endpoint=settings.otel_endpoint, insecure=True)
    )
    provider.add_span_processor(processor)
    trace.set_tracer_provider(provider)

    FastAPIInstrumentor.instrument_app(app)
    HTTPXClientInstrumentor.instrument()
    RedisInstrumentor.instrument()
    SQLAlchemyInstrumentor.instrument()

    logger.info("OpenTelemetry tracing enabled", endpoint=settings.otel_endpoint)


def get_tracer(name: str):
    """Get OpenTelemetry tracer."""
    return trace.get_tracer(name)