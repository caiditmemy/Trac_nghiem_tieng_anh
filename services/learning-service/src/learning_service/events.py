"""Events from other services, received from RabbitMQ (Phase 10).

- exercise.submitted (exercise-service): +20 points and +1 per correct answer, and a streak day. The event carries
  the score, so this service no longer calls exercise-service back to read the submission.
- user.deleted (auth-service): a deleted student's practice rounds, words, streak and points are removed, so the
  weekly ranking no longer shows them. Questions written by a deleted teacher stay in the shared bank.

Every event can arrive twice (the senders deliver at least once): points are keyed by submission, and deleting
what is already gone does nothing.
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
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from learning_service import clock, progress, requestid
from learning_service.db import SessionLocal
from learning_service.models import PracticeAnswer, PracticeSession, StudentPoint, StudentStreak, Vocabulary

log = logging.getLogger(__name__)

EXCHANGE = "nambede.events"
DEAD_LETTER_EXCHANGE = "nambede.dead-letter"
DEAD_LETTER_QUEUE = "nambede.dead-letter"
QUEUE = "learning-service.events"
#: After this many deliveries a failing event moves to nambede.dead-letter instead of blocking the queue
DELIVERY_LIMIT = 5

EXERCISE_SUBMITTED = "exercise.submitted"
USER_DELETED = "user.deleted"
ROUTING_KEYS = (EXERCISE_SUBMITTED, USER_DELETED)


def handle(db: Session, event: dict[str, Any]) -> None:
    """Applies one event to the database. The caller commits."""
    kind = event["type"]
    data = event["data"]
    if kind == EXERCISE_SUBMITTED:
        exercise_submitted(db, data)
    elif kind == USER_DELETED:
        user_deleted(db, data)
    else:
        log.info("Ignoring event %s", kind)


def exercise_submitted(db: Session, data: dict[str, Any]) -> None:
    points = progress.EXERCISE_POINTS + int(data["correctCount"]) * progress.POINTS_PER_CORRECT_ANSWER
    student_id = int(data["studentId"])
    _, created = progress.award(db, student_id, "EXERCISE", f"EXERCISE:{data['submissionId']}", points, data.get("exerciseTitle"))
    if created:
        submitted_at = datetime.fromisoformat(data["submittedAt"]) if data.get("submittedAt") else clock.now()
        progress.record_active_day(db, student_id, clock.local_date(submitted_at))


def user_deleted(db: Session, data: dict[str, Any]) -> None:
    if data["role"] != "STUDENT":
        return
    student_id = int(data["userId"])
    rounds = select(PracticeSession.id).where(PracticeSession.student_id == student_id)
    db.execute(delete(PracticeAnswer).where(PracticeAnswer.session_id.in_(rounds)))
    db.execute(delete(PracticeSession).where(PracticeSession.student_id == student_id))
    db.execute(delete(Vocabulary).where(Vocabulary.student_id == student_id))
    db.execute(delete(StudentStreak).where(StudentStreak.student_id == student_id))
    db.execute(delete(StudentPoint).where(StudentPoint.student_id == student_id))
    log.info("Deleted student %s: practice rounds, words, streak and points removed", student_id)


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
