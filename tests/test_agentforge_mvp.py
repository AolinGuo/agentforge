import httpx
import pytest

from agentforge.api import app
from agentforge.config import get_settings
from agentforge.context import ContextManager
from agentforge.skill_registry import SkillRegistry


@pytest.mark.asyncio
async def test_demo_runs_without_dataset_or_api_key(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    get_settings.cache_clear()

    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://test") as client,
    ):
        response = await client.post("/demo")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "completed"
    assert payload["llm_provider"] == "mock"
    assert payload["plan"][0]["agent"] == "ResearchWorker"
    assert "PlannerAgent" in payload["collaboration_markdown"]
    assert payload["context"]["summary_count"] >= 0


def test_context_manager_prunes_tools_and_summarizes(tmp_path) -> None:
    manager = ContextManager(
        tmp_path / "context.json",
        token_budget=120,
        recent_turns=2,
        summary_every=2,
    )

    manager.add("user", "请分析这个任务")
    manager.add("tool", "raw payload " * 200, kind="tool")
    manager.add("agent", "关键决策：使用滑动窗口")
    manager.add("agent", "下一步：写入摘要")

    assert manager.stats()["summary_count"] >= 1
    assert all(
        "tool detail pruned" not in item.content or len(item.content) < 360
        for item in manager.messages
    )


def test_skill_registry_auto_optimizes_after_failures(tmp_path) -> None:
    registry = SkillRegistry(tmp_path / "skills.json", failure_threshold=0.3, min_attempts=3)

    registry.record_result("planning", success=False, feedback="missing assumptions")
    registry.record_result("planning", success=False, feedback="unclear output")
    record = registry.record_result("planning", success=True)

    assert record.version == 2
    assert record.history
    assert "confidence score" in record.system_prompt
