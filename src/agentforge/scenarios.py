from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    scenario_id: str
    title: str
    description: str
    task: str


DEFAULT_SCENARIOS: dict[str, Scenario] = {
    "job_agentforge": Scenario(
        scenario_id="job_agentforge",
        title="求职项目打磨助手",
        description=(
            "无需外部数据集。系统读取内置求职场景，由 Planner 拆解任务，"
            "Worker 输出项目路线、简历卖点、风险检查与下一步计划。"
        ),
        task="""
你是一个求职项目教练。用户希望把 AgentForge 打造成可以写进算法/Agent 岗简历的项目。

目标岗位 JD 摘要：
- 熟悉 LangGraph/LangChain/AutoGen 等 Agent 框架；
- 理解上下文工程、工具调用、RAG、LLM API 接入和 Docker 部署；
- 能将研究想法工程化落地，有测试和可观测性意识。

已有项目基础：
- FastAPI 服务骨架；
- Docker Compose 一键启动；
- 计划实现 PlannerAgent + WorkerAgent；
- 计划实现 Skill Registry、上下文压缩、协作日志。

请输出：
1. 多 Agent 执行计划；
2. 可直接 demo 的场景；
3. 简历项目亮点；
4. 下一步工程任务。
""".strip(),
    )
}


def get_scenario(scenario_id: str) -> Scenario:
    if scenario_id not in DEFAULT_SCENARIOS:
        raise KeyError(f"unknown scenario: {scenario_id}")
    return DEFAULT_SCENARIOS[scenario_id]

