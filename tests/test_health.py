import httpx
import pytest

from agentforge.api import app


@pytest.mark.asyncio
async def test_health_reports_instance(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("INSTANCE_ID", "test-instance")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))

    from agentforge.config import get_settings

    get_settings.cache_clear()
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://test") as client,
    ):
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json()["instance_id"] == "test-instance"
    assert response.json()["data_dir"] == str(tmp_path)
