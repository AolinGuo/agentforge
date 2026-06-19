# AgentForge

AgentForge is a self-hosted multi-agent orchestration project built for demonstrating
agent planning, worker collaboration, bounded context, skill feedback, and prompt
versioning.

## Local isolation

The repository uses a project-local Python 3.12 virtual environment:

```bash
source .venv/bin/activate
python -m pip install -e ".[dev]"
uvicorn agentforge.api:app --reload
```

Copy `.env.example` to `.env` and keep credentials only in `.env`.

## Docker isolation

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

The `-p` value namespaces the Compose network and volumes, while `APP_PORT` prevents
host-port conflicts. Visit `/health` on each port to verify the isolated instance ID.

