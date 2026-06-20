# AgentForge

AgentForge is a self-hosted multi-agent orchestration project for demonstrating
agent planning, worker collaboration, bounded context, skill feedback, and prompt
versioning.

The project is intentionally runnable without a dataset, an API key, or internet
access. By default it uses deterministic `mock` model output; setting
`LLM_PROVIDER=deepseek` enables live DeepSeek calls through an OpenAI-compatible API.

## What It Demonstrates

- **Planner + Worker + Reviewer orchestration** with LangGraph typed state.
- **Context engineering** using structured state, sliding-window selection,
  periodic summaries, and tool-result pruning.
- **Skill Registry** that tracks calls, success rate, last execution time, prompt
  versions, and feedback-triggered prompt optimization.
- **Collaboration traceability** through JSONL events and a Markdown table.
- **Docker Compose isolation** for one-command startup and multi-instance demos.

## Built-In Scenario

The bundled scenario is a job-facing project coach:

> Given an Agent/LLM job description and the current AgentForge project idea, the
> system plans the project, extracts job-facing signals, drafts resume bullets,
> reviews truthfulness, and returns a collaboration log.

It does not need any external dataset. The scenario is embedded in
`src/agentforge/scenarios.py` and can be replaced with any user task.

## Local Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
uvicorn agentforge.api:app --reload
```

Copy `.env.example` to `.env` for local configuration:

```bash
cp .env.example .env
```

Keep real credentials only in `.env`; it is ignored by Git.

## Run Without a Dataset or API Key

```bash
curl -X POST http://127.0.0.1:8000/demo
```

Or:

```bash
curl -X POST http://127.0.0.1:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{"scenario_id":"job_agentforge","use_live_llm":false}'
```

Useful endpoints:

- `GET /health`
- `GET /scenarios`
- `POST /demo`
- `POST /tasks`
- `GET /context/{task_id}`
- `POST /feedback`

## DeepSeek Mode

DeepSeek is optional. Set local environment variables:

```dotenv
LLM_PROVIDER=deepseek
LLM_MODEL=deepseek-v4-flash
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_API_KEY=your-local-key
```

Then run a live task:

```bash
curl -X POST http://127.0.0.1:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{"scenario_id":"job_agentforge","use_live_llm":true}'
```

## Context Management Choice

AgentForge uses a hybrid policy:

1. **Write:** keep structured task state outside the raw prompt.
2. **Select:** keep only recent high-value turns in the active prompt.
3. **Compress:** periodically summarize older messages into JSON.
4. **Isolate:** prune verbose tool-call details while preserving decisions.

This is more effective for a small self-hosted agent than pushing the entire
history into a long-context window, because it lowers cost, keeps tool noise out
of prompts, and still persists the decision trail.

Context artifacts are stored under `data/context/`.

## Skill Registry

`data/skills.json` stores local skill metadata:

- system prompt
- call count
- success/failure count
- failure rate
- last execution time
- prompt history versions

When a skill failure rate exceeds `SKILL_FAILURE_THRESHOLD` after
`SKILL_MIN_ATTEMPTS`, AgentForge appends a prompt revision and preserves the old
version for rollback.

Feedback example:

```bash
curl -X POST http://127.0.0.1:8000/feedback \
  -H "Content-Type: application/json" \
  -d '{"skill":"planning","success":false,"feedback":"missing assumptions"}'
```

## Docker Isolation

Each Compose project gets its own network and named volumes. Start one instance:

```bash
docker compose -p agentforge-a --env-file .env.a up --build -d
```

Start a second isolated instance with a different port and instance identifier:

```bash
docker compose -p agentforge-b --env-file .env.b up --build -d
```

Example `.env.a`:

```dotenv
INSTANCE_ID=agentforge-a
APP_PORT=8001
```

Example `.env.b`:

```dotenv
INSTANCE_ID=agentforge-b
APP_PORT=8002
```

The `-p` value namespaces the Compose network and volumes, while `APP_PORT`
prevents host-port conflicts. Visit `/health` on each port to verify isolation.

## Validation

```bash
pytest
ruff check .
```

