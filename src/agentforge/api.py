from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI

from agentforge import __version__
from agentforge.config import get_settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_settings().ensure_directories()
    yield


app = FastAPI(
    title="AgentForge",
    version=__version__,
    lifespan=lifespan,
)


@app.get("/health")
async def health() -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok",
        "version": __version__,
        "instance_id": settings.instance_id,
        "data_dir": str(settings.data_dir),
    }

