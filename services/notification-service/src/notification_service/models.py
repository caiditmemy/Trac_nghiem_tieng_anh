"""Tables of notification_db. User and exercise ids come from other services: no foreign key across services."""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from notification_service.db import Base

# BIGINT on PostgreSQL; INTEGER on SQLite (tests), where only INTEGER primary keys autoincrement
Id = BigInteger().with_variant(Integer(), "sqlite")


class Notification(Base):
    """One message for one user. `source_key` makes every event create it at most once (events can arrive twice)."""

    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("source_key", name="uq_notifications_source_key"),)

    id: Mapped[int] = mapped_column(Id, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True)
    #: EXERCISE_ASSIGNED or EXERCISE_DUE_SOON
    kind: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)
    #: Page of the web app to open, e.g. /exercises/4
    link: Mapped[str | None] = mapped_column(String(300))
    source_key: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Deadline(Base):
    """A due date to remind one student of, kept from exercise.assigned until it passes. exercise.submitted ticks it off."""

    __tablename__ = "deadlines"

    exercise_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    student_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False, index=True)
    title: Mapped[str] = mapped_column(String(300))
    class_name: Mapped[str | None] = mapped_column(String(300))
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    submitted: Mapped[bool] = mapped_column(Boolean, default=False)
    reminded: Mapped[bool] = mapped_column(Boolean, default=False)
