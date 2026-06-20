from __future__ import annotations

import json
from collections import Counter, deque
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

try:
    import tiktoken
except ImportError:  # pragma: no cover - pyproject includes tiktoken.
    tiktoken = None


@dataclass
class ContextMessage:
    role: str
    content: str
    kind: str = "message"
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


@dataclass
class ContextSummary:
    content: str
    source_message_count: int
    token_estimate: int
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


class ContextManager:
    """Hybrid context manager for agent runs.

    The policy intentionally follows context-engineering practice rather than only
    extending the prompt: keep structured state outside the prompt, select recent
    turns, compress older turns, and strip verbose tool-call payloads.
    """

    def __init__(
        self,
        storage_path: Path,
        *,
        token_budget: int = 3200,
        recent_turns: int = 8,
        summary_every: int = 4,
    ) -> None:
        self.storage_path = storage_path
        self.token_budget = token_budget
        self.recent_turns = recent_turns
        self.summary_every = summary_every
        self.messages: deque[ContextMessage] = deque()
        self.summaries: list[ContextSummary] = []
        self._encoding = tiktoken.get_encoding("cl100k_base") if tiktoken else None
        self.load()

    def add(
        self,
        role: str,
        content: str,
        *,
        kind: str = "message",
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.messages.append(
            ContextMessage(
                role=role,
                content=self._trim_tool_detail(content) if kind == "tool" else content,
                kind=kind,
                metadata=metadata or {},
            )
        )
        self.compact_if_needed()
        self.persist()

    def compact_if_needed(self) -> bool:
        if len(self.messages) <= self.recent_turns:
            return False

        should_compact = (
            len(self.messages) % self.summary_every == 0
            or self.current_token_estimate() > self.token_budget
        )
        if not should_compact:
            return False

        retained = list(self.messages)[-self.recent_turns :]
        older = list(self.messages)[: -self.recent_turns]
        if not older:
            return False

        summary = self._summarize_messages(older)
        self.summaries.append(summary)
        self.messages = deque(retained)
        return True

    def render_prompt_context(self) -> str:
        summary_block = "\n".join(f"- {summary.content}" for summary in self.summaries[-3:])
        recent_block = "\n".join(
            f"{message.role} [{message.kind}]: {message.content}" for message in self.messages
        )
        if summary_block:
            return f"Persisted summaries:\n{summary_block}\n\nRecent turns:\n{recent_block}"
        return f"Recent turns:\n{recent_block}"

    def current_token_estimate(self) -> int:
        return sum(self.estimate_tokens(message.content) for message in self.messages) + sum(
            self.estimate_tokens(summary.content) for summary in self.summaries[-3:]
        )

    def estimate_tokens(self, text: str) -> int:
        if not text:
            return 0
        if self._encoding:
            return len(self._encoding.encode(text))
        return max(1, len(text) // 4)

    def stats(self) -> dict[str, Any]:
        kinds = Counter(message.kind for message in self.messages)
        roles = Counter(message.role for message in self.messages)
        return {
            "token_budget": self.token_budget,
            "token_estimate": self.current_token_estimate(),
            "recent_message_count": len(self.messages),
            "summary_count": len(self.summaries),
            "message_kinds": dict(kinds),
            "roles": dict(roles),
            "policy": "structured-state + sliding-window + periodic-summary + tool-result-pruning",
        }

    def persist(self) -> None:
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "messages": [asdict(message) for message in self.messages],
            "summaries": [asdict(summary) for summary in self.summaries],
            "stats": self.stats(),
        }
        self.storage_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), "utf-8")

    def load(self) -> None:
        if not self.storage_path.exists():
            return
        payload = json.loads(self.storage_path.read_text("utf-8"))
        self.messages = deque(ContextMessage(**item) for item in payload.get("messages", []))
        self.summaries = [ContextSummary(**item) for item in payload.get("summaries", [])]

    def _summarize_messages(self, messages: list[ContextMessage]) -> ContextSummary:
        important = []
        for message in messages:
            snippet = " ".join(message.content.split())
            if message.kind == "tool":
                snippet = self._trim_tool_detail(snippet, limit=180)
            elif len(snippet) > 220:
                snippet = f"{snippet[:217]}..."
            important.append(f"{message.role}/{message.kind}: {snippet}")

        role_counts = Counter(message.role for message in messages)
        summary_text = (
            f"Compressed {len(messages)} older messages; roles={dict(role_counts)}; "
            f"key trace: {' | '.join(important[:6])}"
        )
        return ContextSummary(
            content=summary_text,
            source_message_count=len(messages),
            token_estimate=self.estimate_tokens(summary_text),
        )

    @staticmethod
    def _trim_tool_detail(content: str, *, limit: int = 300) -> str:
        compact = " ".join(content.split())
        if len(compact) <= limit:
            return compact
        return f"{compact[:limit]}... [tool detail pruned]"

