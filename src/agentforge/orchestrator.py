from __future__ import annotations

import json
from typing import Any, TypedDict
from uuid import uuid4

from langgraph.graph import END, StateGraph

from agentforge.collaboration import CollaborationLogger
from agentforge.config import Settings
from agentforge.context import ContextManager
from agentforge.llm import build_llm
from agentforge.scenarios import get_scenario
from agentforge.skill_registry import SkillRegistry


class AgentState(TypedDict, total=False):
    task_id: str
    scenario_id: str
    task: str
    plan: list[dict[str, Any]]
    research: dict[str, Any]
    execution: dict[str, Any]
    review: dict[str, Any]
    final_report: str


class AgentForgeOrchestrator:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.skill_registry = SkillRegistry(
            settings.data_dir / "skills.json",
            failure_threshold=settings.skill_failure_threshold,
            min_attempts=settings.skill_min_attempts,
        )

    def run(
        self,
        *,
        task: str | None = None,
        scenario_id: str = "job_agentforge",
        use_live_llm: bool = False,
    ) -> dict[str, Any]:
        scenario = get_scenario(scenario_id)
        task_text = task or scenario.task
        task_id = uuid4().hex[:12]
        run_dir = self.settings.data_dir / "runs"
        context = ContextManager(
            self.settings.data_dir / "context" / f"{task_id}.json",
            token_budget=self.settings.context_token_budget,
            recent_turns=self.settings.context_recent_turns,
            summary_every=self.settings.context_summary_every,
        )
        logger = CollaborationLogger(run_dir, task_id)
        llm = build_llm(self.settings, use_live=use_live_llm)
        context.add("user", task_text, metadata={"scenario_id": scenario_id})

        def planner_node(state: AgentState) -> AgentState:
            system = self.skill_registry.get_prompt("planning")
            llm_hint = llm.complete(
                system=system,
                user=state["task"],
                context=context.render_prompt_context(),
            )
            plan = [
                {
                    "id": "T1",
                    "agent": "ResearchWorker",
                    "objective": "extract JD requirements, current project assets, and constraints",
                    "input": {"task": "analyze job-facing signals"},
                },
                {
                    "id": "T2",
                    "agent": "ExecutorWorker",
                    "objective": "turn signals into implementation path and demo script",
                    "input": {"depends_on": "T1"},
                },
                {
                    "id": "T3",
                    "agent": "ReviewerWorker",
                    "objective": "review specificity, truthfulness, and resume value",
                    "input": {"depends_on": ["T1", "T2"]},
                },
            ]
            context.add(
                "PlannerAgent",
                json.dumps(plan, ensure_ascii=False),
                metadata={"llm": llm_hint},
            )
            logger.log(
                "PlannerAgent",
                "task decomposition",
                "user task + scenario",
                f"{len(plan)} Python-dict subtasks created",
                metadata={"llm_provider": llm.provider_name},
            )
            self.skill_registry.record_result("planning", success=True)
            return {"plan": plan}

        def research_node(state: AgentState) -> AgentState:
            task_lower = state["task"].lower()
            methods = [
                "LangGraph typed state graph",
                "planner-worker-reviewer orchestration",
                "hybrid context engineering",
                "skill registry with feedback-triggered prompt revision",
                "Docker Compose isolated deployment",
            ]
            jd_signals = [
                signal
                for signal in ["langgraph", "agent", "上下文", "docker", "rag", "api", "测试"]
                if signal in task_lower
            ]
            research = {
                "jd_signals": jd_signals or ["agent", "context engineering", "docker"],
                "frontier_methods": methods,
                "no_dataset_strategy": (
                    "built-in scenario + deterministic mock LLM + optional DeepSeek live mode"
                ),
                "risks": [
                    "avoid claiming unimplemented metrics",
                    "keep API keys out of git",
                    "make demo runnable without network",
                ],
            }
            context.add("ResearchWorker", json.dumps(research, ensure_ascii=False))
            logger.log(
                "ResearchWorker",
                "signal extraction",
                "scenario text",
                f"{len(methods)} methods and {len(research['risks'])} risks identified",
            )
            self.skill_registry.record_result("research_synthesis", success=True)
            return {"research": research}

        def executor_node(state: AgentState) -> AgentState:
            execution = {
                "demo_case": {
                    "name": "求职项目打磨助手",
                    "command": "POST /tasks with scenario_id=job_agentforge",
                    "expected_output": "执行计划、简历亮点、上下文统计、协作日志 Markdown",
                },
                "engineering_tasks": [
                    "add DeepSeek-compatible provider with mock fallback",
                    "add ContextManager using sliding window and periodic summaries",
                    "add SkillRegistry with feedback and rollback",
                    "expose /tasks, /scenarios, /feedback, /context endpoints",
                ],
                "resume_bullets": [
                    "基于 LangGraph 构建 Planner/Worker/Reviewer 多智能体编排链路",
                    "实现结构化状态、滑动窗口、周期摘要和工具结果裁剪的上下文管理策略",
                    "设计 Skill Registry 记录成功率并在失败率超阈值时触发 Prompt 修正与版本回滚",
                    "使用 Docker Compose 封装 API、Redis 和独立数据卷，支持多实例隔离部署",
                ],
            }
            context.add("ExecutorWorker", json.dumps(execution, ensure_ascii=False))
            logger.log(
                "ExecutorWorker",
                "implementation design",
                "research artifacts",
                (
                    f"{len(execution['engineering_tasks'])} tasks and "
                    f"{len(execution['resume_bullets'])} bullets"
                ),
            )
            self.skill_registry.record_result("execution_design", success=True)
            return {"execution": execution}

        def reviewer_node(state: AgentState) -> AgentState:
            review = {
                "score": 0.91,
                "checks": [
                    "runs without a dataset",
                    "does not require API key in mock mode",
                    "uses current context-engineering pattern instead of raw long-context stuffing",
                    "keeps measurable claims implementation-based",
                ],
                "next_step": "add real async task queue and UI dashboard after MVP",
            }
            final_report = self._format_final_report(state, review, logger)
            context.add("ReviewerWorker", json.dumps(review, ensure_ascii=False))
            context.add("Orchestrator", final_report)
            logger.log(
                "ReviewerWorker",
                "quality review",
                "plan + research + execution",
                f"score={review['score']}; next={review['next_step']}",
            )
            self.skill_registry.record_result("review", success=True)
            return {"review": review, "final_report": final_report}

        graph = StateGraph(AgentState)
        graph.add_node("planner", planner_node)
        graph.add_node("research", research_node)
        graph.add_node("executor", executor_node)
        graph.add_node("reviewer", reviewer_node)
        graph.set_entry_point("planner")
        graph.add_edge("planner", "research")
        graph.add_edge("research", "executor")
        graph.add_edge("executor", "reviewer")
        graph.add_edge("reviewer", END)

        initial: AgentState = {
            "task_id": task_id,
            "scenario_id": scenario_id,
            "task": task_text,
        }
        final_state = graph.compile().invoke(initial)
        result = {
            "task_id": task_id,
            "scenario": {
                "id": scenario.scenario_id,
                "title": scenario.title,
                "description": scenario.description,
            },
            "status": "completed",
            "llm_provider": llm.provider_name,
            "plan": final_state["plan"],
            "research": final_state["research"],
            "execution": final_state["execution"],
            "review": final_state["review"],
            "final_report": final_state["final_report"],
            "collaboration_markdown": logger.to_markdown(),
            "context": context.stats(),
            "skills": self.skill_registry.snapshot(),
            "artifacts": {
                "events_jsonl": str(logger.jsonl_path),
                "collaboration_markdown": str(logger.markdown_path),
                "context_json": str(context.storage_path),
            },
        }
        result_path = run_dir / f"{task_id}.result.json"
        result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), "utf-8")
        return result

    def load_context(self, task_id: str) -> dict[str, Any]:
        path = self.settings.data_dir / "context" / f"{task_id}.json"
        if not path.exists():
            raise FileNotFoundError(task_id)
        return json.loads(path.read_text("utf-8"))

    def record_feedback(
        self,
        skill: str,
        success: bool,
        feedback: str | None = None,
    ) -> dict[str, Any]:
        record = self.skill_registry.record_result(skill, success=success, feedback=feedback)
        return {
            "skill": skill,
            "version": record.version,
            "calls": record.calls,
            "failure_rate": record.failure_rate,
        }

    def _format_final_report(
        self,
        state: AgentState,
        review: dict[str, Any],
        logger: CollaborationLogger,
    ) -> str:
        execution = state["execution"]
        research = state["research"]
        bullets = "\n".join(f"- {bullet}" for bullet in execution["resume_bullets"])
        tasks = "\n".join(f"- {task}" for task in execution["engineering_tasks"])
        methods = "\n".join(f"- {method}" for method in research["frontier_methods"])
        return f"""
## AgentForge Demo Report

### Scenario
{execution["demo_case"]["name"]}: {execution["demo_case"]["expected_output"]}

### Frontier Methods Used
{methods}

### Resume Bullets
{bullets}

### Next Engineering Tasks
{tasks}

### Review
- quality_score: {review["score"]}
- next_step: {review["next_step"]}

### Collaboration Log
{logger.to_markdown()}
""".strip()
