from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

DEFAULT_SKILLS: dict[str, str] = {
    "planning": "Decompose the user task into concrete Python-dict subtasks with owners.",
    "research_synthesis": "Extract facts, constraints, and job-facing signals from provided text.",
    "execution_design": "Turn findings into an implementation plan and resume-ready project story.",
    "review": "Check whether outputs are specific, truthful, and useful for a hiring scenario.",
}


@dataclass
class SkillVersion:
    version: int
    system_prompt: str
    reason: str
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


@dataclass
class SkillRecord:
    name: str
    system_prompt: str
    version: int = 1
    calls: int = 0
    successes: int = 0
    failures: int = 0
    last_executed_at: str | None = None
    history: list[SkillVersion] = field(default_factory=list)

    @property
    def failure_rate(self) -> float:
        if self.calls == 0:
            return 0.0
        return self.failures / self.calls


class SkillRegistry:
    def __init__(
        self,
        path: Path,
        *,
        failure_threshold: float = 0.3,
        min_attempts: int = 10,
    ) -> None:
        self.path = path
        self.failure_threshold = failure_threshold
        self.min_attempts = min_attempts
        self.records = self._load()
        self.ensure_defaults()

    def ensure_defaults(self) -> None:
        changed = False
        for name, prompt in DEFAULT_SKILLS.items():
            if name not in self.records:
                self.records[name] = SkillRecord(name=name, system_prompt=prompt)
                changed = True
        if changed:
            self.persist()

    def get_prompt(self, name: str) -> str:
        return self.records[name].system_prompt

    def record_result(
        self,
        name: str,
        *,
        success: bool,
        feedback: str | None = None,
    ) -> SkillRecord:
        record = self.records[name]
        record.calls += 1
        record.last_executed_at = datetime.now(UTC).isoformat()
        if success:
            record.successes += 1
        else:
            record.failures += 1
        self._maybe_optimize(record, feedback=feedback)
        self.persist()
        return record

    def rollback(self, name: str, version: int) -> SkillRecord:
        record = self.records[name]
        for old in record.history:
            if old.version == version:
                record.history.append(
                    SkillVersion(
                        version=record.version,
                        system_prompt=record.system_prompt,
                        reason=f"rollback target preserved before reverting to v{version}",
                    )
                )
                record.version += 1
                record.system_prompt = old.system_prompt
                self.persist()
                return record
        raise ValueError(f"version {version} not found for skill {name}")

    def snapshot(self) -> dict[str, Any]:
        return {
            name: {
                "version": record.version,
                "calls": record.calls,
                "successes": record.successes,
                "failures": record.failures,
                "failure_rate": round(record.failure_rate, 4),
                "last_executed_at": record.last_executed_at,
            }
            for name, record in self.records.items()
        }

    def persist(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {name: asdict(record) for name, record in self.records.items()}
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), "utf-8")

    def _load(self) -> dict[str, SkillRecord]:
        if not self.path.exists():
            return {}
        payload = json.loads(self.path.read_text("utf-8"))
        records: dict[str, SkillRecord] = {}
        for name, raw in payload.items():
            history = [SkillVersion(**item) for item in raw.get("history", [])]
            records[name] = SkillRecord(
                name=raw["name"],
                system_prompt=raw["system_prompt"],
                version=raw.get("version", 1),
                calls=raw.get("calls", 0),
                successes=raw.get("successes", 0),
                failures=raw.get("failures", 0),
                last_executed_at=raw.get("last_executed_at"),
                history=history,
            )
        return records

    def _maybe_optimize(self, record: SkillRecord, *, feedback: str | None) -> None:
        if record.calls < self.min_attempts or record.failure_rate <= self.failure_threshold:
            return

        record.history.append(
            SkillVersion(
                version=record.version,
                system_prompt=record.system_prompt,
                reason=(
                    f"auto-optimized after failure_rate={record.failure_rate:.2%}; "
                    f"latest_feedback={feedback or 'none'}"
                ),
            )
        )
        record.version += 1
        record.system_prompt = (
            f"{record.system_prompt}\n\n"
            "Revision rule: before answering, explicitly list assumptions, check missing inputs, "
            "and return a confidence score plus one concrete recovery action when uncertainty "
            "is high."
        )
