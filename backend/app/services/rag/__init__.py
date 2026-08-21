"""RAG Service with Multi-Agent Capabilities."""

import time
import uuid
from dataclasses import dataclass
from typing import Any, AsyncGenerator

from app.core.config import settings
from app.core.logging import get_logger
from app.core.monitoring import (
    rag_queries_total,
    rag_query_duration_seconds,
    rag_retrieval_duration_seconds,
    rag_generation_duration_seconds,
    agent_iterations,
    agent_errors_total,
    llm_tokens_used,
)
from app.models import ChatMessage, ChatSession
from app.schemas import ChatRequest, ChatResponse, RAGQueryRequest, RAGQueryResponse
from app.services.llm import get_llm_provider
from app.services.vector_db import vector_db_service

logger = get_logger(__name__)


@dataclass
class AgentStep:
    """Represents a single step in agent execution."""
    tool: str
    input: str
    output: str
    tokens_used: int


@dataclass
class AgentResult:
    """Result of agent execution."""
    answer: str
    steps: list[AgentStep]
    total_tokens: int
    iterations: int
    sources: list[dict[str, Any]]


class RAGService:
    """Service for RAG queries and multi-agent execution."""

    def __init__(self) -> None:
        self._llm_provider = get_llm_provider()
        self._max_iterations = settings.max_agent_iterations

    async def query(self, request: RAGQueryRequest) -> RAGQueryResponse:
        """Execute a RAG query."""
        start_time = time.time()

        with rag_query_duration_seconds.time():
            try:
                # Retrieve relevant documents
                with rag_retrieval_duration_seconds.time():
                    sources = await vector_db_service.search(
                        query=request.query,
                        top_k=request.top_k,
                        filters=request.filters,
                        similarity_threshold=request.similarity_threshold,
                    )

                if not sources:
                    rag_queries_total.labels(status="no_results").inc()
                    return RAGQueryResponse(
                        answer="I couldn't find any relevant information to answer your question.",
                        sources=[],
                        confidence=0.0,
                        tokens_used=0,
                        duration_ms=int((time.time() - start_time) * 1000),
                    )

                # Generate answer
                with rag_generation_duration_seconds.time():
                    answer, tokens_used = await self._generate_answer(
                        query=request.query,
                        sources=sources,
                    )

                duration_ms = int((time.time() - start_time) * 1000)

                rag_queries_total.labels(status="success").inc()

                logger.info(
                    "RAG query completed",
                    query=request.query[:100],
                    sources=len(sources),
                    tokens=tokens_used,
                    duration_ms=duration_ms,
                )

                return RAGQueryResponse(
                    answer=answer,
                    sources=[
                        {
                            "id": s["id"],
                            "content": s["content"],
                            "metadata": s["metadata"],
                            "similarity": s["similarity"],
                        }
                        for s in sources
                    ],
                    confidence=min(s["similarity"] for s in sources) if sources else 0.0,
                    tokens_used=tokens_used,
                    duration_ms=duration_ms,
                )

            except Exception as e:
                rag_queries_total.labels(status="error").inc()
                logger.error("RAG query failed", error=str(e))
                raise

    async def _generate_answer(
        self,
        query: str,
        sources: list[dict[str, Any]],
    ) -> tuple[str, int]:
        """Generate answer from retrieved sources."""
        # Build context from sources
        context_parts = []
        for i, source in enumerate(sources):
            context_parts.append(f"[Source {i + 1}]\n{source['content']}")

        context = "\n\n".join(context_parts)

        # Truncate if too long
        max_context = settings.max_context_length
        if len(context) > max_context:
            context = context[:max_context] + "..."

        system_prompt = """You are a helpful AI assistant that answers questions based on the provided context.
Use only the information from the context to answer. If the context doesn't contain enough information,
say so clearly. Cite sources using [Source X] format."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {query}"},
        ]

        response = await self._llm_provider.generate(
            messages=messages,
            temperature=0.3,
            max_tokens=2000,
        )

        return response.content, response.tokens_used

    async def chat(self, request: ChatRequest) -> ChatResponse:
        """Handle a chat request with optional RAG."""
        session = None
        if request.session_id:
            # In a real implementation, fetch session from database
            pass

        if request.use_rag:
            # Use RAG for answer
            rag_request = RAGQueryRequest(
                query=request.message,
                top_k=request.top_k,
            )
            rag_response = await self.query(rag_request)

            answer = rag_response.answer
            sources = rag_response.sources
            tokens_used = rag_response.tokens_used
        else:
            # Direct LLM chat
            messages = []
            if request.system_prompt:
                messages.append({"role": "system", "content": request.system_prompt})
            messages.append({"role": "user", "content": request.message})

            response = await self._llm_provider.generate(
                messages=messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
            )
            answer = response.content
            sources = []
            tokens_used = response.tokens_used

        # Create response message
        message = ChatMessage(
            id=uuid.uuid4(),
            session_id=request.session_id or uuid.uuid4(),
            role="assistant",
            content=answer,
            token_count=tokens_used,
            metadata={"sources": len(sources)},
        )

        return ChatResponse(
            message=message,
            session_id=request.session_id or uuid.uuid4(),
            sources=sources,
        )

    async def chat_stream(self, request: ChatRequest) -> AsyncGenerator[str, None]:
        """Stream chat response."""
        if request.use_rag:
            rag_request = RAGQueryRequest(query=request.message, top_k=request.top_k)
            rag_response = await self.query(rag_request)
            answer = rag_response.answer
        else:
            messages = []
            if request.system_prompt:
                messages.append({"role": "system", "content": request.system_prompt})
            messages.append({"role": "user", "content": request.message})

            stream = await self._llm_provider.generate(
                messages=messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                stream=True,
            )

            async for chunk in stream:
                yield chunk
            return

        # Simulate streaming for RAG response
        words = answer.split()
        for i, word in enumerate(words):
            yield word + (" " if i < len(words) - 1 else "")

    async def execute_agent(
        self,
        query: str,
        session_id: uuid.UUID | None = None,
        system_prompt: str | None = None,
        available_tools: list[str] | None = None,
    ) -> AgentResult:
        """
        Execute a multi-agent workflow for complex queries.
        This implements a ReAct-style agent with tool use.
        """
        start_time = time.time()
        steps: list[AgentStep] = []
        total_tokens = 0
        iterations = 0

        tools = available_tools or ["search", "calculate", "analyze"]

        # System prompt for agent
        agent_system_prompt = system_prompt or """You are an AI agent that can use tools to answer complex questions.
Available tools: search (vector search), calculate (math), analyze (data analysis).
Think step by step. For each step, decide which tool to use and what input to provide.
Format: TOOL: tool_name | INPUT: your_input
After getting result, continue or provide final answer."""

        messages = [
            {"role": "system", "content": agent_system_prompt},
            {"role": "user", "content": query},
        ]

        while iterations < self._max_iterations:
            iterations += 1

            response = await self._llm_provider.generate(
                messages=messages,
                temperature=0.3,
                max_tokens=2000,
            )

            total_tokens += response.tokens_used
            content = response.content

            # Check for tool use
            if "TOOL:" in content:
                tool_line = content.split("TOOL:")[-1].split("\n")[0].strip()
                if "|" in tool_line:
                    tool_name, tool_input = tool_line.split("|", 1)
                    tool_name = tool_name.strip()
                    tool_input = tool_input.replace("INPUT:", "").strip()

                    # Execute tool
                    tool_output = await self._execute_tool(tool_name, tool_input)
                    tool_tokens = self._llm_provider.count_tokens(tool_output)
                    total_tokens += tool_tokens

                    steps.append(AgentStep(
                        tool=tool_name,
                        input=tool_input,
                        output=tool_output,
                        tokens_used=tool_tokens,
                    ))

                    # Add tool result to conversation
                    messages.append({"role": "assistant", "content": content})
                    messages.append({"role": "user", "content": f"TOOL RESULT: {tool_output}"})
                    continue

            # No tool use, final answer
            duration_ms = int((time.time() - start_time) * 1000)

            agent_iterations.observe(iterations)

            logger.info(
                "Agent execution completed",
                query=query[:100],
                iterations=iterations,
                tools_used=[s.tool for s in steps],
                tokens=total_tokens,
                duration_ms=duration_ms,
            )

            return AgentResult(
                answer=content,
                steps=steps,
                total_tokens=total_tokens,
                iterations=iterations,
                sources=[{"tool": s.tool, "input": s.input, "output": s.output} for s in steps],
            )

        # Max iterations reached
        agent_errors_total.labels(agent_type="react", error_type="max_iterations").inc()
        return AgentResult(
            answer="I reached the maximum number of iterations without finding a complete answer.",
            steps=steps,
            total_tokens=total_tokens,
            iterations=iterations,
            sources=[],
        )

    async def _execute_tool(self, tool_name: str, tool_input: str) -> str:
        """Execute a tool and return result."""
        if tool_name == "search":
            results = await vector_db_service.search(
                query=tool_input,
                top_k=3,
            )
            return "\n\n".join([f"[Result {i+1}] {r['content'][:500]}" for i, r in enumerate(results)])

        elif tool_name == "calculate":
            try:
                # Safe evaluation of math expressions
                import ast
                import operator

                operators = {
                    ast.Add: operator.add,
                    ast.Sub: operator.sub,
                    ast.Mult: operator.mul,
                    ast.Div: operator.truediv,
                    ast.Pow: operator.pow,
                    ast.Mod: operator.mod,
                }

                def eval_expr(node):
                    if isinstance(node, ast.Constant):
                        return node.value
                    elif isinstance(node, ast.BinOp):
                        return operators[type(node.op)](eval_expr(node.left), eval_expr(node.right))
                    elif isinstance(node, ast.UnaryOp):
                        if isinstance(node.op, ast.USub):
                            return -eval_expr(node.operand)
                    raise ValueError("Invalid expression")

                tree = ast.parse(tool_input, mode="eval")
                result = eval_expr(tree.body)
                return str(result)
            except Exception as e:
                return f"Calculation error: {e}"

        elif tool_name == "analyze":
            # Simple analysis - count words, chars, etc.
            words = tool_input.split()
            return f"Analysis: {len(words)} words, {len(tool_input)} characters, {len(set(words))} unique words"

        else:
            return f"Unknown tool: {tool_name}"


rag_service = RAGService()