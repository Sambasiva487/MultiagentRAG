# Multi-Agent RAG System

A production-ready Multi-Agent Retrieval-Augmented Generation (RAG) system built with FastAPI, React, ChromaDB, and Ollama/OpenAI.

## 🚀 Features

- **Multi-Agent RAG**: ReAct-style agents with tool use (search, calculate, analyze)
- **Document Processing**: PDF, DOCX, TXT, MD, HTML, JSON support with chunking and embeddings
- **Vector Search**: ChromaDB with cosine similarity and optional reranking
- **Multiple LLM Providers**: OpenAI, Ollama (local), Azure OpenAI
- **Real-time Streaming**: Server-Sent Events for chat responses
- **Authentication**: JWT-based auth with refresh tokens
- **Monitoring**: Prometheus metrics + Grafana dashboards
- **Background Tasks**: Celery with Redis for async processing
- **Containerized**: Docker Compose for full stack deployment

## 🏗️ Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   React     │────▶│   FastAPI   │────▶│  PostgreSQL │
│  Frontend   │     │   Backend   │     │  (Metadata) │
└─────────────┘     └──────┬──────┘     └─────────────┘
                           │
                    ┌──────┴──────┐
                    │             │
              ┌─────▼─────┐ ┌─────▼─────┐
              │ ChromaDB  │ │   Redis   │
              │ (Vectors) │ │ (Cache/Q) │
              └─────┬─────┘ └─────┬─────┘
                    │             │
              ┌─────▼─────┐ ┌─────▼─────┐
              │  Ollama   │ │  Celery   │
              │   (LLM)   │ │ (Workers) │
              └───────────┘ └───────────┘
```

## 📦 Quick Start

### Prerequisites

- Docker & Docker Compose
- 8GB+ RAM (for Ollama models)
- NVIDIA GPU (optional, for faster inference)

### Development

```bash
# Clone and navigate
cd multi-agent-rag

# Copy environment template
cp .env.example .env

# Start all services
docker-compose up -d

# View logs
docker-compose logs -f backend

# Run tests
docker-compose exec backend pytest

# Access services
# Frontend: http://localhost:3000
# API Docs: http://localhost:8000/docs
# Grafana: http://localhost:3001 (admin/admin)
# Prometheus: http://localhost:9090
```

### Manual Development Setup

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
# Edit .env with your settings
alembic upgrade head
uvicorn app.main:app --reload

# Frontend (in another terminal)
cd frontend
npm install
npm run dev
```

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | Required |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |
| `CHROMADB_HOST` | ChromaDB host | `localhost` |
| `CHROMADB_PORT` | ChromaDB port | `8000` |
| `OLLAMA_HOST` | Ollama API host | `http://localhost:11434` |
| `LLM_PROVIDER` | LLM provider (openai/ollama/azure) | `ollama` |
| `OPENAI_API_KEY` | OpenAI API key | Optional |
| `AZURE_OPENAI_ENDPOINT` | Azure OpenAI endpoint | Optional |
| `SECRET_KEY` | JWT secret (min 32 chars) | Required |
| `DEBUG` | Debug mode | `false` |

### LLM Models

**Ollama (Local):**
```bash
# Pull models
docker-compose exec ollama ollama pull llama3.1:8b
docker-compose exec ollama ollama pull nomic-embed-text:latest
```

**OpenAI:**
```bash
export OPENAI_API_KEY=your-key
export LLM_PROVIDER=openai
```

## 📚 API Documentation

### Core Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/v1/health` | Health check |
| `POST` | `/api/v1/documents` | Upload document |
| `GET` | `/api/v1/documents` | List documents |
| `GET` | `/api/v1/documents/{id}` | Get document |
| `DELETE` | `/api/v1/documents/{id}` | Delete document |
| `POST` | `/api/v1/chat` | Chat with RAG |
| `POST` | `/api/v1/chat/stream` | Stream chat |
| `POST` | `/api/v1/chat/rag` | Direct RAG query |
| `POST` | `/api/v1/chat/agent` | Agent execution |
| `GET` | `/api/v1/sessions` | List sessions |
| `POST` | `/api/v1/sessions` | Create session |

### Example: Upload Document

```bash
curl -X POST http://localhost:8000/api/v1/documents \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "file=@document.pdf"
```

### Example: Chat with RAG

```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What is the main topic of the document?",
    "use_rag": true,
    "top_k": 5
  }'
```

### Example: Agent Execution

```bash
curl -X POST http://localhost:8000/api/v1/chat/agent \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Calculate the total tokens used across all documents and search for documents about AI",
    "tools": ["search", "calculate"]
  }'
```

## 🧪 Testing

```bash
# Backend tests
cd backend
pytest -v --cov=app --cov-report=html

# Frontend tests
cd frontend
npm test
npm run test:ui

# Integration tests
docker-compose -f docker-compose.test.yml up --abort-on-container-exit
```

## 📊 Monitoring

### Prometheus Metrics

Key metrics exposed at `/metrics`:

- `http_requests_total` - Request count by method/endpoint/status
- `http_request_duration_seconds` - Request latency histogram
- `rag_queries_total` - RAG query count by status
- `rag_query_duration_seconds` - RAG query latency
- `llm_tokens_used_total` - Token usage by model/type
- `vector_db_operations_total` - Vector DB operations
- `document_ingestion_total` - Document processing count
- `celery_tasks_total` - Background task count

### Grafana Dashboards

Pre-built dashboard at `monitoring/grafana/dashboards/rag-system.json` includes:

- Service health status
- Request rate & latency
- RAG query performance
- LLM token usage
- Document ingestion stats
- Vector DB operations
- Celery task queue

## 🔒 Security

- JWT authentication with short-lived access tokens
- Refresh token rotation
- Rate limiting on API endpoints
- CORS configuration
- Security headers via Nginx
- Input validation with Pydantic
- SQL injection prevention via SQLAlchemy ORM

## 🚀 Deployment

### Production Checklist

- [ ] Set strong `SECRET_KEY` (64+ chars)
- [ ] Configure SSL/TLS certificates
- [ ] Set up PostgreSQL with proper backups
- [ ] Configure Redis persistence
- [ ] Set up ChromaDB persistence volume
- [ ] Configure log aggregation
- [ ] Set up alerting rules in Prometheus
- [ ] Configure backup strategy for vector DB
- [ ] Set up CI/CD pipeline

### Kubernetes Deployment

Helm charts available in `infra/helm/`:

```bash
helm install rag-system ./infra/helm/rag-system \
  --set postgres.password=$POSTGRES_PASSWORD \
  --set secretKey=$SECRET_KEY \
  --set ollama.enabled=true
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting
5. Submit a pull request

### Code Style

- **Backend**: Ruff, Black, MyPy
- **Frontend**: ESLint, Prettier, TypeScript strict mode

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

## 🙏 Acknowledgments

- [FastAPI](https://fastapi.tiangolo.com/)
- [LangChain](https://langchain.com/)
- [ChromaDB](https://www.trychroma.com/)
- [Ollama](https://ollama.ai/)
- [React](https://react.dev/)
- [Tailwind CSS](https://tailwindcss.com/)