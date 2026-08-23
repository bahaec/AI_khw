"""Application configuration. Environment access belongs in this module only."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated settings loaded from environment and an optional .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="KHW_",
        extra="ignore",
    )

    data_dir: Path = Path("data")
    db_path: Path | None = None
    offline: bool = True
    demo_mode: bool = False
    devin_api_key: str | None = Field(default=None, validation_alias="DEVIN_API_KEY")
    llm_api_key: str | None = Field(default=None, validation_alias="LLM_API_KEY")
    llm_provider_model: str | None = None

    @property
    def resolved_db_path(self) -> Path:
        """Return the configured path, creating no files as a side effect."""
        return self.db_path or self.data_dir / "khw.duckdb"


def get_settings() -> Settings:
    """Build settings for a command invocation."""
    return Settings()
