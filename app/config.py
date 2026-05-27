from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


load_dotenv()


class Settings(BaseSettings):
    environment: str = Field(default="development", alias="ENVIRONMENT")
    api_key: str = Field(default="", alias="API_KEY")
    reddit_client_id: str = Field(default="", alias="REDDIT_CLIENT_ID")
    reddit_client_secret: str = Field(default="", alias="REDDIT_CLIENT_SECRET")
    reddit_user_agent: str = Field(
        default="crawl-reddit-leads/0.1",
        alias="REDDIT_USER_AGENT",
    )
    database_path: Path = Field(default=Path("./data/leads.sqlite3"), alias="DATABASE_PATH")
    request_timeout_seconds: int = Field(default=20, alias="REQUEST_TIMEOUT_SECONDS")
    min_seconds_between_reddit_calls: float = Field(
        default=1.2,
        alias="MIN_SECONDS_BETWEEN_REDDIT_CALLS",
    )
    scheduled_scan_enabled: bool = Field(default=False, alias="SCHEDULED_SCAN_ENABLED")
    scheduled_scan_interval_minutes: int = Field(default=60, alias="SCHEDULED_SCAN_INTERVAL_MINUTES")
    scheduled_scan_subreddits: list[str] = Field(
        default_factory=list,
        alias="SCHEDULED_SCAN_SUBREDDITS",
    )
    scheduled_scan_queries: list[str] = Field(
        default_factory=list,
        alias="SCHEDULED_SCAN_QUERIES",
    )
    scheduled_scan_limit_per_query: int = Field(default=25, alias="SCHEDULED_SCAN_LIMIT_PER_QUERY")
    scheduled_scan_time_filter: str = Field(default="week", alias="SCHEDULED_SCAN_TIME_FILTER")
    scheduled_scan_min_intent_score: int = Field(default=2, alias="SCHEDULED_SCAN_MIN_INTENT_SCORE")

    model_config = SettingsConfigDict(extra="ignore")

    @field_validator("scheduled_scan_subreddits", mode="before")
    @classmethod
    def parse_csv_list(cls, value: object) -> list[str]:
        if value is None or value == "":
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return [item.strip() for item in str(value).split(",") if item.strip()]

    @field_validator("scheduled_scan_queries", mode="before")
    @classmethod
    def parse_query_list(cls, value: object) -> list[str]:
        if value is None or value == "":
            return []
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        return [item.strip() for item in str(value).split("|") if item.strip()]

    @property
    def reddit_is_configured(self) -> bool:
        return bool(self.reddit_client_id and self.reddit_client_secret)

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def auth_is_configured(self) -> bool:
        return bool(self.api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
