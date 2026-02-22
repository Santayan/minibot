"""Configuration schema using Pydantic."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field


class AlpacaConfig(BaseModel):
    """Alpaca Trading API configuration."""

    enabled: bool = False
    api_key: str = ""
    secret_key: str = ""
    paper: bool = True  # True = paper trading, False = live
    # Optional URL overrides (leave empty to use alpaca-py defaults)
    base_url: str = ""  # Trading API: https://paper-api.alpaca.markets (paper) or https://api.alpaca.markets (live)
    data_url: str = ""  # Market Data API: https://data.alpaca.markets


class DiscordConfig(BaseModel):
    """Discord gateway configuration."""

    enabled: bool = False
    token: str = ""  # Bot token from Discord Developer Portal
    allow_from: list[str] = []  # Discord user IDs; empty = allow all
    allow_channels: list[str] = []  # Channel IDs; empty = allow all channels
    respond_only_when_mentioned: bool = True  # In server channels; DMs always get a reply


class DatabaseConfig(BaseModel):
    """PostgreSQL database configuration. Values can be overridden by env: DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD."""

    enabled: bool = False
    host: str = "localhost"
    port: int = 5432
    name: str = "postgres"
    user: str = "postgres"
    password: str = ""


class WeatherConfig(BaseModel):
    """Weather feature configuration. Uses Open-Meteo (free, no API key)."""

    enabled: bool = False


class BraveSearchConfig(BaseModel):
    """Brave Search API configuration. API key can be set via BRAVE_SEARCH_API_KEY env."""

    enabled: bool = False
    api_key: str = ""


class NewsAPIConfig(BaseModel):
    """NewsAPI.org configuration. API key can be set via NEWSAPI_API_KEY env."""

    enabled: bool = False
    api_key: str = ""


class AlphaVantageConfig(BaseModel):
    """Alpha Vantage API configuration (stock data, quotes). API key via ALPHAVANTAGE_API_KEY env."""

    enabled: bool = False
    api_key: str = ""


class FredConfig(BaseModel):
    """FRED (Federal Reserve Economic Data) API configuration. API key via FRED_API_KEY env."""

    enabled: bool = False
    api_key: str = ""


class GoogleConfig(BaseModel):
    """Google APIs (Gmail, Calendar) OAuth configuration. Paths overridable via GOOGLE_CREDENTIALS_FILE, GOOGLE_TOKEN_FILE."""

    enabled: bool = False
    credentials_file: str = ""  # Path to OAuth client secret JSON
    token_file: str = "~/.minibot/google_token.json"  # Where to store/load refresh token


class HeartbeatConfig(BaseModel):
    """Periodic heartbeat: agent runs on a timer, reads HEARTBEAT.md, replies HEARTBEAT_OK or an alert."""

    enabled: bool = False
    every_minutes: int = 30
    # Where to send alerts: "last" = last channel that sent a message; "none" = don't send
    target: Literal["last", "none"] = "last"
    # Optional: fixed Discord channel ID for alerts (overrides "last" when set)
    target_channel_id: str = ""
    prompt: str = (
        "Read HEARTBEAT.md if it exists (workspace context). Follow it strictly. "
        "Do not infer or repeat old tasks from prior chats. If nothing needs attention, reply HEARTBEAT_OK."
    )
    ack_max_chars: int = 300
    # Optional: only run heartbeats in this time window (local time, HH:MM). Empty = no limit.
    active_hours_start: str = ""
    active_hours_end: str = ""


class Config(BaseModel):
    """Root configuration for minibot."""

    provider: Literal["openrouter", "openai", "minimax"] = "openrouter"
    api_key: str = ""
    api_base: str | None = None
    model: str = "anthropic/claude-3.5-sonnet"
    workspace: str = "~/.minibot/workspace"
    alpaca: AlpacaConfig = Field(default_factory=AlpacaConfig)
    discord: DiscordConfig = Field(default_factory=DiscordConfig)
    db: DatabaseConfig = Field(default_factory=DatabaseConfig)
    weather: WeatherConfig = Field(default_factory=WeatherConfig)
    brave_search: BraveSearchConfig = Field(default_factory=BraveSearchConfig)
    newsapi: NewsAPIConfig = Field(default_factory=NewsAPIConfig)
    alphavantage: AlphaVantageConfig = Field(default_factory=AlphaVantageConfig)
    fred: FredConfig = Field(default_factory=FredConfig)
    google: GoogleConfig = Field(default_factory=GoogleConfig)
    heartbeat: HeartbeatConfig = Field(default_factory=HeartbeatConfig)

    @property
    def workspace_path(self) -> Path:
        """Get expanded workspace path."""
        return Path(self.workspace).expanduser().resolve()

    def get_api_base(self) -> str | None:
        """Return api_base; for minimax default to https://api.minimax.io/v1."""
        if self.api_base:
            return self.api_base
        if self.provider == "minimax":
            return "https://api.minimax.io/v1"
        return None
