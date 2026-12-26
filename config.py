from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

try:  # pragma: no cover - optional dependency
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except ImportError:  # pragma: no cover
    pass


@lru_cache(maxsize=1)
def get_settings() -> dict:
    """Load application settings from environment / .env file."""
    raw_key = os.getenv("TAVILY_API_KEY", "").strip()
    api_key = "" if raw_key in ("", "your_tavily_api_key_here") else raw_key

    mock_env = os.getenv("MOCK_MODE")
    if mock_env is None:
        mock_mode = not bool(api_key)
    else:
        mock_mode = mock_env.lower() == "true" or not bool(api_key)

    raw_db_path = os.getenv("DB_PATH", "signalward.db").strip() or "signalward.db"
    if raw_db_path != ":memory:" and not Path(raw_db_path).is_absolute():
        db_path = str(BASE_DIR / raw_db_path)
    else:
        db_path = raw_db_path

    return {
        "APP_NAME": "Signalward",
        "TAVILY_API_KEY": api_key,
        "MOCK_MODE": mock_mode,
        "DB_PATH": db_path,
        "PORT": int(os.getenv("PORT", "8000")),
        "WEBHOOK_URL": os.getenv("WEBHOOK_URL", ""),
    }
