"""LLM Provider Abstraction and Implementations."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, AsyncGenerator

from app.core.config import settings
from app.core.logging import get_logger
from app.core.monitoring import (
    llm_tokens_used,
    llm_request_duration_seconds,
)

logger = get_logger(__name__)


@dataclass
class LLMResponse:
    """Standardized LLM response."""
    content: str
    tokens_used: int
    model: str
    finish_reason: str | None = None
    metadata: dict[str, Any] | None = None


@dataclass
class EmbeddingResponse:
    """Standardized embedding response."""
    embeddings: list[list[float]]
    tokens_used: int
    model: str


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    async def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int | None = None,
        stream: bool = False,
        **kwargs,
    ) -> LLMResponse | AsyncGenerator[str, None]:
        """Generate a response from the LLM."""
        pass

    @abstractmethod
    async def embed(self, texts: list[str]) -> EmbeddingResponse:
        """Generate embeddings for texts."""
        pass

    @abstractmethod
    async def count_tokens(self, text: str) -> int:
        """Count tokens in text."""
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Get the model name."""
        pass

    @property
    @abstractmethod
    def embedding_model_name(self) -> str:
        """Get the embedding model name."""
        pass


class OpenAIProvider(LLMProvider):
    """OpenAI API provider."""

    def __init__(self) -> None:
        if not settings.openai_api_key:
            raise ValueError("OpenAI API key not configured")

        from openai import AsyncOpenAI

        self._client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            timeout=60.0,
        )
        self._model = settings.openai_model
        self._embedding_model = settings.openai_embedding_model

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def embedding_model_name(self) -> str:
        return self._embedding_model

    async def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int | None = None,
        stream: bool = False,
        **kwargs,
    ) -> LLMResponse | AsyncGenerator[str, None]:
        with llm_request_duration_seconds.labels(model=self._model).time():
            try:
                if stream:
                    return self._generate_stream(messages, temperature, max_tokens, **kwargs)

                response = await self._client.chat.completions.create(
                    model=self._model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )

                tokens_used = response.usage.total_tokens if response.usage else 0
                llm_tokens_used.labels(model=self._model, type="completion").inc(tokens_used)

                return LLMResponse(
                    content=response.choices[0].message.content or "",
                    tokens_used=tokens_used,
                    model=self._model,
                    finish_reason=response.choices[0].finish_reason,
                )
            except Exception as e:
                logger.error("OpenAI generation failed", error=str(e))
                raise

    async def _generate_stream(
        self,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int | None,
        **kwargs,
    ) -> AsyncGenerator[str, None]:
        stream = await self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
            **kwargs,
        )

        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    async def embed(self, texts: list[str]) -> EmbeddingResponse:
        with llm_request_duration_seconds.labels(model=self._embedding_model).time():
            try:
                response = await self._client.embeddings.create(
                    model=self._embedding_model,
                    input=texts,
                )

                tokens_used = response.usage.total_tokens if response.usage else 0
                llm_tokens_used.labels(model=self._embedding_model, type="embedding").inc(tokens_used)

                embeddings = [data.embedding for data in response.data]
                return EmbeddingResponse(
                    embeddings=embeddings,
                    tokens_used=tokens_used,
                    model=self._embedding_model,
                )
            except Exception as e:
                logger.error("OpenAI embedding failed", error=str(e))
                raise

    async def count_tokens(self, text: str) -> int:
        import tiktoken

        try:
            encoding = tiktoken.encoding_for_model(self._model)
        except KeyError:
            encoding = tiktoken.get_encoding("cl100k_base")

        return len(encoding.encode(text))


class OllamaProvider(LLMProvider):
    """Ollama local LLM provider."""

    def __init__(self) -> None:
        import ollama

        self._client = ollama.AsyncClient(
            host=settings.ollama_host,
        )
        self._model = settings.ollama_model
        self._embedding_model = settings.ollama_embedding_model
        self._timeout = settings.ollama_timeout

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def embedding_model_name(self) -> str:
        return self._embedding_model

    async def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int | None = None,
        stream: bool = False,
        **kwargs,
    ) -> LLMResponse | AsyncGenerator[str, None]:
        with llm_request_duration_seconds.labels(model=self._model).time():
            try:
                options = {
                    "temperature": temperature,
                    "num_predict": max_tokens or -1,
                }

                if stream:
                    return self._generate_stream(messages, options, **kwargs)

                response = await self._client.chat(
                    model=self._model,
                    messages=messages,
                    options=options,
                    **kwargs,
                )

                tokens_used = self._estimate_tokens(response["message"]["content"])
                llm_tokens_used.labels(model=self._model, type="completion").inc(tokens_used)

                return LLMResponse(
                    content=response["message"]["content"],
                    tokens_used=tokens_used,
                    model=self._model,
                    finish_reason=response.get("done_reason"),
                )
            except Exception as e:
                logger.error("Ollama generation failed", error=str(e))
                raise

    async def _generate_stream(
        self,
        messages: list[dict[str, str]],
        options: dict[str, Any],
        **kwargs,
    ) -> AsyncGenerator[str, None]:
        stream = await self._client.chat(
            model=self._model,
            messages=messages,
            options=options,
            stream=True,
            **kwargs,
        )

        async for chunk in stream:
            if chunk["message"]["content"]:
                yield chunk["message"]["content"]

    async def embed(self, texts: list[str]) -> EmbeddingResponse:
        with llm_request_duration_seconds.labels(model=self._embedding_model).time():
            try:
                embeddings = []
                total_tokens = 0

                for text in texts:
                    response = await self._client.embeddings(
                        model=self._embedding_model,
                        prompt=text,
                    )
                    embeddings.append(response["embedding"])
                    total_tokens += self._estimate_tokens(text)

                llm_tokens_used.labels(model=self._embedding_model, type="embedding").inc(total_tokens)

                return EmbeddingResponse(
                    embeddings=embeddings,
                    tokens_used=total_tokens,
                    model=self._embedding_model,
                )
            except Exception as e:
                logger.error("Ollama embedding failed", error=str(e))
                raise

    async def count_tokens(self, text: str) -> int:
        return self._estimate_tokens(text)

    def _estimate_tokens(self, text: str) -> int:
        return len(text) // 4


class AzureOpenAIProvider(LLMProvider):
    """Azure OpenAI provider."""

    def __init__(self) -> None:
        if not settings.azure_openai_endpoint or not settings.azure_openai_api_key:
            raise ValueError("Azure OpenAI credentials not configured")

        from openai import AsyncAzureOpenAI

        self._client = AsyncAzureOpenAI(
            azure_endpoint=settings.azure_openai_endpoint,
            api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_api_version,
            timeout=60.0,
        )
        self._model = settings.azure_openai_deployment_name
        self._embedding_model = settings.azure_openai_embedding_deployment

    @property
    def model_name(self) -> str:
        return self._model

    @property
    def embedding_model_name(self) -> str:
        return self._embedding_model

    async def generate(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int | None = None,
        stream: bool = False,
        **kwargs,
    ) -> LLMResponse | AsyncGenerator[str, None]:
        with llm_request_duration_seconds.labels(model=self._model).time():
            try:
                if stream:
                    return self._generate_stream(messages, temperature, max_tokens, **kwargs)

                response = await self._client.chat.completions.create(
                    model=self._model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )

                tokens_used = response.usage.total_tokens if response.usage else 0
                llm_tokens_used.labels(model=self._model, type="completion").inc(tokens_used)

                return LLMResponse(
                    content=response.choices[0].message.content or "",
                    tokens_used=tokens_used,
                    model=self._model,
                    finish_reason=response.choices[0].finish_reason,
                )
            except Exception as e:
                logger.error("Azure OpenAI generation failed", error=str(e))
                raise

    async def _generate_stream(
        self,
        messages: list[dict[str, str]],
        temperature: float,
        max_tokens: int | None,
        **kwargs,
    ) -> AsyncGenerator[str, None]:
        stream = await self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
            **kwargs,
        )

        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    async def embed(self, texts: list[str]) -> EmbeddingResponse:
        with llm_request_duration_seconds.labels(model=self._embedding_model).time():
            try:
                response = await self._client.embeddings.create(
                    model=self._embedding_model,
                    input=texts,
                )

                tokens_used = response.usage.total_tokens if response.usage else 0
                llm_tokens_used.labels(model=self._embedding_model, type="embedding").inc(tokens_used)

                embeddings = [data.embedding for data in response.data]
                return EmbeddingResponse(
                    embeddings=embeddings,
                    tokens_used=tokens_used,
                    model=self._embedding_model,
                )
            except Exception as e:
                logger.error("Azure OpenAI embedding failed", error=str(e))
                raise

    async def count_tokens(self, text: str) -> int:
        import tiktoken

        try:
            encoding = tiktoken.encoding_for_model(self._model)
        except KeyError:
            encoding = tiktoken.get_encoding("cl100k_base")

        return len(encoding.encode(text))


def get_llm_provider() -> LLMProvider:
    """Factory function to get the configured LLM provider."""
    provider_map = {
        "openai": OpenAIProvider,
        "ollama": OllamaProvider,
        "azure": AzureOpenAIProvider,
    }

    provider_class = provider_map.get(settings.llm_provider)
    if not provider_class:
        raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")

    return provider_class()