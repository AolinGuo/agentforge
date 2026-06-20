from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from agentforge.config import Settings


class LLMClient(Protocol):
    provider_name: str

    def complete(self, *, system: str, user: str, context: str = "") -> str:
        """Return a short completion for agent assistance."""


@dataclass
class MockLLMClient:
    reason: str = "offline deterministic mode"
    provider_name: str = "mock"

    def complete(self, *, system: str, user: str, context: str = "") -> str:
        return (
            f"[mock:{self.reason}] {system.splitlines()[0][:80]} | "
            f"task={user[:160]} | context_tokens_hint={len(context.split())}"
        )


class DeepSeekClient:
    provider_name = "deepseek"

    def __init__(self, settings: Settings) -> None:
        from openai import OpenAI

        api_key = settings.deepseek_api_key or settings.openai_api_key
        if not api_key:
            raise ValueError("DEEPSEEK_API_KEY is required for live DeepSeek mode")
        self.model = settings.llm_model or "deepseek-v4-flash"
        self.client = OpenAI(api_key=api_key, base_url=settings.deepseek_base_url)

    def complete(self, *, system: str, user: str, context: str = "") -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=0.2,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": f"{context}\n\nTask:\n{user}"},
            ],
        )
        return response.choices[0].message.content or ""


def build_llm(settings: Settings, *, use_live: bool = False) -> LLMClient:
    if not use_live or settings.llm_provider.lower() == "mock":
        return MockLLMClient()
    if settings.llm_provider.lower() == "deepseek":
        try:
            return DeepSeekClient(settings)
        except ValueError as exc:
            return MockLLMClient(reason=str(exc))
    return MockLLMClient(reason=f"unsupported provider: {settings.llm_provider}")

