from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables (docker compose) or the repo-root .env when run locally."""

    model_config = SettingsConfigDict(env_file=("../../.env", ".env"), extra="ignore")

    database_url: str = "postgresql+psycopg://nambede:nambede@localhost:5432/notification_db"
    jwt_issuer: str = "nambede-auth"
    #: auth-service's public keys: tokens are checked here (RS256), never signed
    jwks_url: str = "http://localhost:8081/.well-known/jwks.json"
    #: RabbitMQ, e.g. amqp://nambede:nambede@rabbitmq:5672/. Unset (tests, a quick local run): no events are received
    rabbitmq_url: str | None = None
    #: Due dates are written in this time zone
    app_timezone: str = "Asia/Ho_Chi_Minh"
    #: Students who have not submitted are reminded this many hours before the due date
    reminder_hours: int = 24
    #: How often the reminder job looks for due dates; 0 turns it off (tests)
    reminder_interval_seconds: float = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
