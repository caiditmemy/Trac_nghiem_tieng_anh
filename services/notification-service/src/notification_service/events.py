"""Events from other services, received from RabbitMQ. This service has no other input: it never calls a service.

- exercise.assigned (exercise-service): a notification for each student of the class, and a due date to remind.
- exercise.submitted (exercise-service): that student is not reminded of that exercise any more.
- user.deleted (auth-service): the user's notifications and due dates are removed.

Every event can arrive twice (the senders deliver at least once): notifications are keyed by their source, and
ticking off or deleting twice changes nothing.
"""

import json
import logging
import threading
import time
from datetime import datetime
from typing import Any

import pika
from pika.adapters.blocking_connection import BlockingChannel
from pika.exceptions import AMQPError
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from notification_service import clock, requestid
from notification_service.db import SessionLocal
from notification_service.models import Deadline, Notification

log = logging.getLogger(__name__)

EXCHANGE = "nambede.events"
DEAD_LETTER_EXCHANGE = "nambede.dead-letter"
DEAD_LETTER_QUEUE = "nambede.dead-letter"
QUEUE = "notification-service.events"
#: After this many deliveries a failing event moves to nambede.dead-letter instead of blocking the queue
DELIVERY_LIMIT = 5

EXERCISE_ASSIGNED = "exercise.assigned"
EXERCISE_SUBMITTED = "exercise.submitted"
USER_DELETED = "user.deleted"
ROUTING_KEYS = (EXERCISE_ASSIGNED, EXERCISE_SUBMITTED, USER_DELETED)


def notify(db: Session, user_id: int, kind: str, title: str, body: str, link: str | None, source_key: str) -> bool:
    """Adds a notification unless this source already made one. Returns whether it was added."""
    if db.scalar(select(Notification.id).where(Notification.source_key == source_key)) is not None:
        return False
    db.add(Notification(user_id=user_id, kind=kind, title=title, body=body, link=link, source_key=source_key, created_at=clock.now()))
    db.flush()
    return True


def handle(db: Session, event: dict[str, Any]) -> None:
    """Applies one event to the database. The caller commits."""
    kind = event["type"]
    data = event["data"]
    if kind == EXERCISE_ASSIGNED:
        exercise_assigned(db, data)
    elif kind == EXERCISE_SUBMITTED:
        db.execute(
            update(Deadline)
            .where(Deadline.exercise_id == int(data["exerciseId"]), Deadline.student_id == int(data["studentId"]))
            .values(submitted=True)
        )
    elif kind == USER_DELETED:
        user_id = int(data["userId"])
        db.execute(delete(Notification).where(Notification.user_id == user_id))
        db.execute(delete(Deadline).where(Deadline.student_id == user_id))
    else:
        log.info("Ignoring event %s", kind)


def exercise_assigned(db: Session, data: dict[str, Any]) -> None:
    exercise_id = int(data["exerciseId"])
    due_at = datetime.fromisoformat(data["dueAt"])
    class_name = data.get("className")
    body = f"Lớp {class_name}. Hạn nộp {clock.local_text(due_at)}." if class_name else f"Hạn nộp {clock.local_text(due_at)}."
    for student_id in data["studentIds"]:
        notify(db, int(student_id), "EXERCISE_ASSIGNED", f"Bài tập mới: {data['title']}", body, f"/exercises/{exercise_id}",
               f"ASSIGNED:{exercise_id}:{student_id}")
        if db.get(Deadline, (exercise_id, int(student_id))) is None:
            db.add(Deadline(exercise_id=exercise_id, student_id=int(student_id), title=data["title"], class_name=class_name,
                            due_at=due_at, submitted=False, reminded=False))
    log.info("Exercise %s assigned: %d student(s) notified", exercise_id, len(data["studentIds"]))


def declare(channel: BlockingChannel) -> None:
    """The exchange, the dead-letter queue and this service's queue. Declaring them again is harmless."""
    channel.exchange_declare(EXCHANGE, exchange_type="topic", durable=True)
    channel.exchange_declare(DEAD_LETTER_EXCHANGE, exchange_type="fanout", durable=True)
    channel.queue_declare(DEAD_LETTER_QUEUE, durable=True)
    channel.queue_bind(DEAD_LETTER_QUEUE, DEAD_LETTER_EXCHANGE)
    channel.queue_declare(
        QUEUE,
        durable=True,
        arguments={"x-queue-type": "quorum", "x-delivery-limit": DELIVERY_LIMIT, "x-dead-letter-exchange": DEAD_LETTER_EXCHANGE},
    )
    for key in ROUTING_KEYS:
        channel.queue_bind(QUEUE, EXCHANGE, routing_key=key)


def process(body: bytes) -> bool:
    """Handles one message in its own transaction. False: the message is not an event and never will be."""
    try:
        event = json.loads(body)
    except ValueError:
        event = None
    if not isinstance(event, dict) or "type" not in event or "data" not in event:
        log.error("Not an event, moved to the dead-letter queue: %r", body[:200])
        return False
    # The id of the client request that caused the event, so the logs connect across services
    token = requestid.use(event.get("requestId"))
    try:
        with SessionLocal() as db:
            handle(db, event)
            db.commit()
    finally:
        requestid.reset(token)
    return True


class Consumer:
    """Receives events on a background thread. RabbitMQ down: the service keeps answering HTTP and reconnects."""

    RECONNECT_SECONDS = 5

    def __init__(self, url: str) -> None:
        self.url = url
        self.connected = False
        self._stopping = threading.Event()
        self._connection: pika.BlockingConnection | None = None
        self._thread = threading.Thread(target=self._run, name="events-consumer", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        connection = self._connection
        if connection is not None and connection.is_open:
            try:
                connection.add_callback_threadsafe(connection.close)
            except AMQPError:
                pass
        self._thread.join(timeout=5)

    def _run(self) -> None:
        while not self._stopping.is_set():
            try:
                self._connection = pika.BlockingConnection(pika.URLParameters(self.url))
                channel = self._connection.channel()
                declare(channel)
                channel.basic_qos(prefetch_count=10)
                channel.basic_consume(QUEUE, self._on_message)
                self.connected = True
                log.info("Listening for %s on RabbitMQ", ", ".join(ROUTING_KEYS))
                channel.start_consuming()
            # OSError: while the broker's container is stopped its host name does not even resolve (socket.gaierror)
            except (AMQPError, OSError) as exc:
                if not self._stopping.is_set():
                    log.warning("RabbitMQ unavailable (%s), retrying in %s s", exc.__class__.__name__, self.RECONNECT_SECONDS)
            except Exception:
                # Never let the thread die: without it this service would stop receiving events until restarted
                log.exception("Event consumer failed, reconnecting in %s s", self.RECONNECT_SECONDS)
            finally:
                self.connected = False
            self._stopping.wait(self.RECONNECT_SECONDS)

    def _on_message(self, channel: BlockingChannel, method: Any, _properties: Any, body: bytes) -> None:
        try:
            ok = process(body)
        except Exception:
            # Database down or a bug: give it back to the queue, which counts deliveries and dead-letters it at the limit
            log.exception("Event failed, handing it back to the queue")
            time.sleep(1)
            channel.basic_nack(method.delivery_tag, requeue=True)
            return
        if ok:
            channel.basic_ack(method.delivery_tag)
        else:
            channel.basic_nack(method.delivery_tag, requeue=False)
