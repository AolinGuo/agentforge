from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    instance_id: str = "agentforge-local"
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    redis_url: str = "redis://localhost:6379/0"
    llm_provider: str = "openai"
    llm_model: str = ""
    openai_api_key: str = ""
    openai_base_url: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings

