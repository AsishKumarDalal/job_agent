"""Environment settings for models, budgets, and SQLite paths.

Input: environment variables (see .env.example). Output: Settings object.
Run: .venv/bin/python -m pytest test/test_llm_structured.py -q
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(value: str | None, default: int) -> int:
    try:
        return int(value) if value not in (None, "") else default
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    llm_provider: str = ""
    llm_api_key: str = ""
    llm_base_url: str = ""
    primary_model: str = ""
    fallback_model: str = ""
    fallback_provider: str = ""
    fallback_api_key: str = ""
    fallback_base_url: str = ""
    llm_max_retries: int = 2
    llm_timeout_seconds: int = 60
    auto_approve_plan: bool = False
    max_prompt_tokens: int = 12000
    batch_size: int = 40
    checkpointer: str = "sqlite"
    db_dir: str = "db"
    app_db_path_override: str = ""
    checkpoint_db_path_override: str = ""
    jobspy_proxy: str = ""

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            llm_provider=os.getenv("LLM_PROVIDER", "").strip().lower(),
            llm_api_key=os.getenv("LLM_API_KEY", ""),
            llm_base_url=os.getenv("LLM_BASE_URL", "").strip(),
            primary_model=os.getenv("PRIMARY_MODEL", ""),
            fallback_model=os.getenv("FALLBACK_MODEL", ""),
            fallback_provider=os.getenv("FALLBACK_PROVIDER", "").strip().lower(),
            fallback_api_key=os.getenv("FALLBACK_API_KEY", ""),
            fallback_base_url=os.getenv("FALLBACK_BASE_URL", "").strip(),
            llm_max_retries=_int(os.getenv("LLM_MAX_RETRIES"), 2),
            llm_timeout_seconds=_int(os.getenv("LLM_TIMEOUT_SECONDS"), 60),
            auto_approve_plan=_bool(os.getenv("AUTO_APPROVE_PLAN"), False),
            max_prompt_tokens=_int(os.getenv("MAX_PROMPT_TOKENS"), 12000),
            batch_size=_int(os.getenv("BATCH_SIZE"), 40),
            checkpointer=os.getenv("CHECKPOINTER", "sqlite").strip().lower() or "sqlite",
            db_dir=os.getenv("DB_DIR", "db"),
            app_db_path_override=os.getenv("APP_DB_PATH", ""),
            checkpoint_db_path_override=os.getenv("CHECKPOINT_DB_PATH", ""),
            jobspy_proxy=os.getenv("JOBSPY_PROXY", ""),
        )

    def app_db_path(self) -> Path:
        if self.app_db_path_override:
            return Path(self.app_db_path_override)
        return Path(self.db_dir) / "app.db"

    def checkpoint_db_path(self) -> Path:
        if self.checkpoint_db_path_override:
            return Path(self.checkpoint_db_path_override)
        return Path(self.db_dir) / "checkpoints.sqlite"


def load_settings() -> Settings:
    return Settings.from_env()
