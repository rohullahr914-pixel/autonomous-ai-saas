from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from packages.core.config import get_settings


class LLMProvider(ABC):
    @abstractmethod
    async def generate(self, system: str, prompt: str) -> str:
        raise NotImplementedError


class LocalReasoningProvider(LLMProvider):
    async def generate(self, system: str, prompt: str) -> str:
        lines = [line.strip() for line in prompt.splitlines() if line.strip()]
        joined = " ".join(lines)
        if len(joined) > 1600:
            joined = f"{joined[:1600]}..."
        focus_terms = sorted({word.strip(".,:;()[]{}").lower() for word in joined.split() if len(word) > 5})[:10]
        bullets = [
            f"Objective: {joined or 'No content supplied.'}",
            f"System guidance applied: {system[:240]}",
            "Key considerations: " + (", ".join(focus_terms) if focus_terms else "scope, reliability, validation"),
            "Next action: execute the smallest verified step, persist the result, and report status.",
        ]
        return "\n".join(f"- {bullet}" for bullet in bullets)


class OpenAICompatibleProvider(LLMProvider):
    async def generate(self, system: str, prompt: str) -> str:
        settings = get_settings()
        api_key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else ""
        if not api_key:
            return await LocalReasoningProvider().generate(system, prompt)
        async with httpx.AsyncClient(base_url=settings.llm_api_base, timeout=60) as client:
            response = await client.post(
                "/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": settings.llm_model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.2,
                },
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]


def get_llm_provider() -> LLMProvider:
    provider = get_settings().llm_provider.lower()
    if provider in {"openai", "openai-compatible", "compatible"}:
        return OpenAICompatibleProvider()
    return LocalReasoningProvider()

