"""Current time and local formatting. Everything asks clock.now(), so tests can move time forward."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from notification_service.config import get_settings


def now() -> datetime:
    return datetime.now(UTC)


def as_utc(moment: datetime) -> datetime:
    """SQLite (tests) gives back naive datetimes; they are stored in UTC."""
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment.astimezone(UTC)


def local_text(moment: datetime) -> str:
    """e.g. 17:00 ngày 12/10/2026, in Vietnam time by default."""
    return as_utc(moment).astimezone(ZoneInfo(get_settings().app_timezone)).strftime("%H:%M ngày %d/%m/%Y")
