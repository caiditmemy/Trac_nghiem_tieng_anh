"""Due-date reminders: a job that runs every minute and tells students who have not submitted yet."""

import logging
import threading
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from notification_service import clock
from notification_service.config import get_settings
from notification_service.db import SessionLocal
from notification_service.events import notify
from notification_service.models import Deadline

log = logging.getLogger(__name__)

#: Due dates are kept a day after they pass, then forgotten
KEEP_AFTER_DUE = timedelta(days=1)


def send_reminders(db: Session, now: datetime) -> int:
    """One reminder per student and exercise, `reminder_hours` before the due date, unless already submitted.
    Returns how many were sent. The caller commits."""
    hours = get_settings().reminder_hours
    due_soon = db.scalars(
        select(Deadline).where(
            Deadline.submitted.is_(False),
            Deadline.reminded.is_(False),
            Deadline.due_at > now,
            Deadline.due_at <= now + timedelta(hours=hours),
        )
    ).all()
    for deadline in due_soon:
        left = clock.as_utc(deadline.due_at) - now
        hours_left = max(1, round(left.total_seconds() / 3600))
        body = f"Hạn nộp {clock.local_text(deadline.due_at)}, còn khoảng {hours_left} giờ. Bạn chưa nộp bài này."
        notify(db, deadline.student_id, "EXERCISE_DUE_SOON", f"Sắp hết hạn: {deadline.title}", body,
               f"/exercises/{deadline.exercise_id}", f"DUE:{deadline.exercise_id}:{deadline.student_id}")
        deadline.reminded = True
    # synchronize_session=False: no need to update the objects already loaded, and it keeps SQLAlchemy from comparing
    # due dates in Python (SQLite in the tests gives them back without a time zone)
    db.execute(delete(Deadline).where(Deadline.due_at < now - KEEP_AFTER_DUE).execution_options(synchronize_session=False))
    return len(due_soon)


class ReminderJob:
    """Runs send_reminders on a background thread every `reminder_interval_seconds`."""

    def __init__(self, interval_seconds: float) -> None:
        self.interval = interval_seconds
        self._stopping = threading.Event()
        self._thread = threading.Thread(target=self._run, name="reminders", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        self._thread.join(timeout=5)

    def _run(self) -> None:
        while not self._stopping.wait(self.interval):
            try:
                with SessionLocal() as db:
                    sent = send_reminders(db, clock.now())
                    db.commit()
                if sent:
                    log.info("Sent %d due-date reminder(s)", sent)
            except Exception:
                # Database down: try again on the next run
                log.exception("Reminder run failed")
