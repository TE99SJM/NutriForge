"""Runtime configuration from environment variables (prefix NUTRIFORGE_)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="NUTRIFORGE_", env_file=".env", extra="ignore")

    data_dir: Path = Path("./data")
    database_url: str | None = None  # default: sqlite file inside data_dir
    static_dir: Path | None = None  # built frontend; served at / when present
    # Comma-separated datasets to import on first start when the food table is empty.
    # Values: sr_legacy, foundation. Empty disables automatic import.
    auto_import: str = ""
    # Allow downloading archives from fdc.nal.usda.gov when a dataset is not already in data_dir/imports.
    allow_download: bool = True
    log_level: str = "info"

    @property
    def imports_dir(self) -> Path:
        return self.data_dir / "imports"

    @property
    def backups_dir(self) -> Path:
        return self.data_dir / "backups"

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.data_dir / 'nutriforge.db').resolve()}"


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.data_dir.mkdir(parents=True, exist_ok=True)
    s.imports_dir.mkdir(parents=True, exist_ok=True)
    s.backups_dir.mkdir(parents=True, exist_ok=True)
    return s
