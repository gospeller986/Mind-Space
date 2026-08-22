"""
LLM provider factory — returns a LangChain chat model based on config.
Supports: ollama (default, medgemma) | groq
"""
from functools import lru_cache
from typing import Any

from config import settings


@lru_cache(maxsize=1)
def get_llm(temperature: float = 0.7) -> Any:
    provider = settings.llm_provider.lower()

    if provider == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            temperature=temperature,
        )

    if provider == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(
            model=settings.groq_model,
            api_key=settings.groq_api_key,
            temperature=temperature,
        )

    raise ValueError(f"Unknown LLM_PROVIDER: {provider!r}. Use 'ollama' or 'groq'.")


@lru_cache(maxsize=1)
def get_classifier_llm() -> Any:
    """Low-temperature LLM for classification tasks (guardrails)."""
    provider = settings.llm_provider.lower()

    if provider == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            temperature=0.0,
        )

    if provider == "groq":
        from langchain_groq import ChatGroq
        return ChatGroq(
            model=settings.groq_model,
            api_key=settings.groq_api_key,
            temperature=0.0,
        )

    raise ValueError(f"Unknown LLM_PROVIDER: {provider!r}. Use 'ollama' or 'groq'.")
