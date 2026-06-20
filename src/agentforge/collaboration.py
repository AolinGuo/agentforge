from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@dataclass
class CollaborationEvent:
    agent: str
    action: str
    input_summary: str
    output_summary: str
    status: str = "ok"
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


class CollaborationLogger:
    def __init__(self, run_dir: Path, task_id: str) -> None:
        self.run_dir = run_dir
        self.task_id = task_id
        self.events: list[CollaborationEvent] = []
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.jsonl_path = self.run_dir / f"{task_id}.events.jsonl"
        self.markdown_path = self.run_dir / f"{task_id}.collaboration.md"

    def log(
        self,
        agent: str,
        action: str,
        input_summary: str,
        output_summary: str,
        *,
        status: str = "ok",
        metadata: dict[str, Any] | None = None,
    ) -> None:
        event = CollaborationEvent(
            agent=agent,
            action=action,
            input_summary=input_summary,
            output_summary=output_summary,
            status=status,
            metadata=metadata or {},
        )
        self.events.append(event)
        with self.jsonl_path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(asdict(event), ensure_ascii=False) + "\n")
        self.markdown_path.write_text(self.to_markdown(), "utf-8")

    def to_markdown(self) -> str:
        rows = [
            "| # | Agent | Action | Input | Output | Status |",
            "|---:|---|---|---|---|---|",
        ]
        for idx, event in enumerate(self.events, 1):
            agent = self._escape(event.agent)
            action = self._escape(event.action)
            input_summary = self._escape(event.input_summary)
            output_summary = self._escape(event.output_summary)
            status = self._escape(event.status)
            rows.append(
                f"| {idx} | {agent} | {action} | {input_summary} | {output_summary} | {status} |"
            )
        return "\n".join(rows) + "\n"

    @staticmethod
    def _escape(text: str) -> str:
        return " ".join(text.replace("|", "\\|").split())
