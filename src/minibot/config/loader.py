"""Config file loading and saving."""

import json
import os
from pathlib import Path

from minibot.config.schema import Config, DatabaseConfig


def _overlay_db_env(data: dict) -> None:
    """Overlay DB_* environment variables onto config['db'] if present."""
    if "db" not in data:
        data["db"] = {}
    env_map = {
        "DB_HOST": "host",
        "DB_NAME": "name",
        "DB_USER": "user",
        "DB_PASSWORD": "password",
    }
    for env_key, attr in env_map.items():
        if env_key in os.environ:
            data["db"][attr] = os.environ[env_key]
    if "DB_PORT" in os.environ:
        try:
            data["db"]["port"] = int(os.environ["DB_PORT"])
        except ValueError:
            pass


def _overlay_brave_search_env(data: dict) -> None:
    """Overlay BRAVE_SEARCH_API_KEY onto config['brave_search'] if present."""
    if "brave_search" not in data:
        data["brave_search"] = {}
    if "BRAVE_SEARCH_API_KEY" in os.environ:
        data["brave_search"]["api_key"] = os.environ["BRAVE_SEARCH_API_KEY"]


def _overlay_newsapi_env(data: dict) -> None:
    """Overlay NEWSAPI_API_KEY onto config['newsapi'] if present."""
    if "newsapi" not in data:
        data["newsapi"] = {}
    if "NEWSAPI_API_KEY" in os.environ:
        data["newsapi"]["api_key"] = os.environ["NEWSAPI_API_KEY"]


def _overlay_alphavantage_env(data: dict) -> None:
    """Overlay ALPHAVANTAGE_API_KEY onto config['alphavantage'] if present."""
    if "alphavantage" not in data:
        data["alphavantage"] = {}
    if "ALPHAVANTAGE_API_KEY" in os.environ:
        data["alphavantage"]["api_key"] = os.environ["ALPHAVANTAGE_API_KEY"]


def _overlay_fred_env(data: dict) -> None:
    """Overlay FRED_API_KEY onto config['fred'] if present."""
    if "fred" not in data:
        data["fred"] = {}
    if "FRED_API_KEY" in os.environ:
        data["fred"]["api_key"] = os.environ["FRED_API_KEY"]


def _overlay_google_env(data: dict) -> None:
    """Overlay GOOGLE_CREDENTIALS_FILE and GOOGLE_TOKEN_FILE onto config['google'] if present."""
    if "google" not in data:
        data["google"] = {}
    if "GOOGLE_CREDENTIALS_FILE" in os.environ:
        data["google"]["credentials_file"] = os.environ["GOOGLE_CREDENTIALS_FILE"]
    if "GOOGLE_TOKEN_FILE" in os.environ:
        data["google"]["token_file"] = os.environ["GOOGLE_TOKEN_FILE"]


def get_config_path() -> Path:
    """Return path to config file (~/.minibot/config.json)."""
    return Path.home() / ".minibot" / "config.json"


def get_data_dir() -> Path:
    """Return minibot data directory (~/.minibot)."""
    return Path.home() / ".minibot"


def load_config() -> Config:
    """Load config from JSON file. Raises if file missing or invalid. DB_* env vars override db section."""
    path = get_config_path()
    if not path.exists():
        raise FileNotFoundError(f"Config not found at {path}. Run 'minibot onboard' first.")
    data = json.loads(path.read_text(encoding="utf-8"))
    _overlay_db_env(data)
    _overlay_brave_search_env(data)
    _overlay_newsapi_env(data)
    _overlay_alphavantage_env(data)
    _overlay_fred_env(data)
    _overlay_google_env(data)
    return Config.model_validate(data)


def save_config(config: Config) -> None:
    """Save config to JSON file."""
    path = get_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(config.model_dump_json(indent=2), encoding="utf-8")


def get_workspace_path(config: Config | None = None) -> Path:
    """Return workspace path; load config if not provided."""
    if config is None:
        config = load_config()
    return config.workspace_path
