"""Gemini settings, read from the environment / .env files at access time.
Independent of app.config, so it cannot clash with the rest of the project."""
import os
from pathlib import Path

from dotenv import load_dotenv

_BACKEND = Path(__file__).resolve().parents[2]            # .../SepsisWatch/backend
for _env in (_BACKEND.parent / ".env", _BACKEND / ".env"):  # root .env first, then backend/.env
    load_dotenv(_env)                                       # never overrides values already set


class AgentSettings:
    @property
    def gemini_api_key(self) -> str:
        return os.getenv("GEMINI_API_KEY", "").strip()

    @property
    def gemini_model(self) -> str:
        return os.getenv("GEMINI_MODEL", "gemini-3.7-flash").strip()

    @property
    def gemini_max_attempts(self) -> int:
        return int(os.getenv("GEMINI_MAX_ATTEMPTS", "3"))

    @property
    def gemini_timeout_seconds(self) -> int:
        return int(os.getenv("GEMINI_TIMEOUT_SECONDS", "90"))


agent_settings = AgentSettings()