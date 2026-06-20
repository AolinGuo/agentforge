from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from agentforge import __version__
from agentforge.config import get_settings
from agentforge.orchestrator import AgentForgeOrchestrator
from agentforge.scenarios import DEFAULT_SCENARIOS


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_settings().ensure_directories()
    yield


app = FastAPI(
    title="AgentForge",
    version=__version__,
    lifespan=lifespan,
)


class TaskRequest(BaseModel):
    task: str | None = Field(
        default=None,
        description="Optional custom task. If omitted, the selected built-in scenario is used.",
    )
    scenario_id: str = "job_agentforge"
    use_live_llm: bool = Field(
        default=False,
        description="When false, AgentForge runs fully offline with deterministic mock LLM output.",
    )


class FeedbackRequest(BaseModel):
    skill: str
    success: bool
    feedback: str | None = None


@app.get("/health")
async def health() -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok",
        "version": __version__,
        "instance_id": settings.instance_id,
        "data_dir": str(settings.data_dir),
    }


@app.get("/scenarios")
async def scenarios() -> dict[str, Any]:
    return {
        scenario_id: {
            "title": scenario.title,
            "description": scenario.description,
            "task_preview": scenario.task[:500],
        }
        for scenario_id, scenario in DEFAULT_SCENARIOS.items()
    }


@app.post("/tasks")
async def run_task(request: TaskRequest) -> dict[str, Any]:
    orchestrator = AgentForgeOrchestrator(get_settings())
    try:
        return orchestrator.run(
            task=request.task,
            scenario_id=request.scenario_id,
            use_live_llm=request.use_live_llm,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/demo")
async def run_demo() -> dict[str, Any]:
    orchestrator = AgentForgeOrchestrator(get_settings())
    return orchestrator.run(scenario_id="job_agentforge", use_live_llm=False)


@app.get("/context/{task_id}")
async def get_context(task_id: str) -> dict[str, Any]:
    orchestrator = AgentForgeOrchestrator(get_settings())
    try:
        return orchestrator.load_context(task_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"context not found: {task_id}") from exc


@app.post("/feedback")
async def record_feedback(request: FeedbackRequest) -> dict[str, Any]:
    orchestrator = AgentForgeOrchestrator(get_settings())
    try:
        return orchestrator.record_feedback(
            request.skill,
            success=request.success,
            feedback=request.feedback,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"skill not found: {request.skill}") from exc
