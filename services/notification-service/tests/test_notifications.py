"""Events in, notifications out: exercise.assigned, exercise.submitted, user.deleted and the due-date reminders."""

import socket
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from notification_service import clock, events, reminders
from notification_service.models import Deadline, Notification

NOW = datetime(2026, 10, 10, 3, 0, tzinfo=UTC)  # 10:00 in Vietnam


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: NOW)


def assigned(exercise_id: int, students: list[int], due: datetime, title: str = "Bài 1: Thì hiện tại") -> dict:
    """An exercise.assigned event as exercise-service's outbox writes it."""
    return {
        "id": f"evt-a{exercise_id}",
        "type": "exercise.assigned",
        "occurredAt": "2026-10-10T03:00:00Z",
        "requestId": "req-1",
        "data": {"exerciseId": exercise_id, "title": title, "classId": 1, "className": "Tiếng Anh 10A1", "teacherId": 3,
                 "dueAt": due.isoformat().replace("+00:00", "Z"), "studentIds": students},
    }


def submitted(exercise_id: int, student_id: int) -> dict:
    return {"id": f"evt-s{exercise_id}-{student_id}", "type": "exercise.submitted", "occurredAt": "2026-10-10T03:00:00Z",
            "data": {"submissionId": 50, "exerciseId": exercise_id, "studentId": student_id, "correctCount": 1}}


def deliver(session_factory, event: dict) -> None:
    with session_factory() as db:
        events.handle(db, event)
        db.commit()


def remind(session_factory, at: datetime) -> int:
    with session_factory() as db:
        sent = reminders.send_reminders(db, at)
        db.commit()
    return sent


def test_students_of_the_class_are_told_about_a_new_exercise(client, auth_header, session_factory):
    deliver(session_factory, assigned(4, [2, 5], NOW + timedelta(days=3)))
    deliver(session_factory, assigned(4, [2, 5], NOW + timedelta(days=3)))  # delivered twice: still one notification

    inbox = client.get("/notifications", headers=auth_header("2"))
    assert inbox.status_code == 200
    body = inbox.json()
    assert body["unread"] == 1
    item = body["items"][0]
    assert (item["kind"], item["title"], item["link"], item["read"]) == ("EXERCISE_ASSIGNED", "Bài tập mới: Bài 1: Thì hiện tại", "/exercises/4", False)
    # The due date in Vietnam time
    assert item["body"] == "Lớp Tiếng Anh 10A1. Hạn nộp 10:00 ngày 13/10/2026."
    assert client.get("/notifications", headers=auth_header("5")).json()["unread"] == 1
    # Someone outside the class sees nothing
    assert client.get("/notifications", headers=auth_header("6")).json() == {"unread": 0, "items": []}


def test_reading_notifications(client, auth_header, session_factory):
    deliver(session_factory, assigned(4, [2], NOW + timedelta(days=3)))
    deliver(session_factory, assigned(5, [2], NOW + timedelta(days=4), title="Bài 2"))
    items = client.get("/notifications", headers=auth_header("2")).json()["items"]
    assert [item["title"] for item in items] == ["Bài tập mới: Bài 2", "Bài tập mới: Bài 1: Thì hiện tại"]

    # Another user cannot touch it: 404, as if it did not exist
    assert client.post(f"/notifications/{items[0]['id']}/read", headers=auth_header("5")).status_code == 404
    assert client.post(f"/notifications/{items[0]['id']}/read", headers=auth_header("2")).status_code == 204
    assert client.get("/notifications", headers=auth_header("2")).json()["unread"] == 1
    assert client.post("/notifications/read-all", headers=auth_header("2")).status_code == 204
    inbox = client.get("/notifications", headers=auth_header("2")).json()
    assert inbox["unread"] == 0 and all(item["read"] for item in inbox["items"])
    assert client.get("/notifications?limit=1", headers=auth_header("2")).json()["items"][0]["title"] == "Bài tập mới: Bài 2"


def test_students_who_have_not_submitted_are_reminded_once_a_day_before(client, auth_header, session_factory):
    deliver(session_factory, assigned(4, [2, 5, 6], NOW + timedelta(hours=30)))
    deliver(session_factory, submitted(4, 5))

    assert remind(session_factory, NOW) == 0  # 30 hours left: too early
    assert remind(session_factory, NOW + timedelta(hours=7)) == 2  # 23 hours left: students 2 and 6, not 5
    assert remind(session_factory, NOW + timedelta(hours=8)) == 0  # already reminded

    reminder = client.get("/notifications", headers=auth_header("2")).json()["items"][0]
    assert (reminder["kind"], reminder["title"]) == ("EXERCISE_DUE_SOON", "Sắp hết hạn: Bài 1: Thì hiện tại")
    assert reminder["body"] == "Hạn nộp 16:00 ngày 11/10/2026, còn khoảng 23 giờ. Bạn chưa nộp bài này."
    assert [item["kind"] for item in client.get("/notifications", headers=auth_header("5")).json()["items"]] == ["EXERCISE_ASSIGNED"]


def test_no_reminder_after_the_due_date_and_old_due_dates_are_forgotten(session_factory):
    deliver(session_factory, assigned(4, [2], NOW - timedelta(hours=1)))

    assert remind(session_factory, NOW) == 0
    assert remind(session_factory, NOW + timedelta(days=2)) == 0
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Deadline)) == 0


def test_a_deleted_user_leaves_nothing_behind(client, auth_header, session_factory):
    deliver(session_factory, assigned(4, [2, 5], NOW + timedelta(hours=10)))
    remind(session_factory, NOW)
    deleted = {"id": "evt-d", "type": "user.deleted", "occurredAt": "2026-10-10T04:00:00Z", "data": {"userId": 2, "role": "STUDENT"}}
    deliver(session_factory, deleted)
    deliver(session_factory, deleted)

    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == 2)) == 0
        assert db.scalar(select(func.count()).select_from(Deadline).where(Deadline.student_id == 2)) == 0
    assert client.get("/notifications", headers=auth_header("5")).json()["unread"] == 2


def test_notifications_need_a_token(client):
    response = client.get("/notifications")
    assert response.status_code == 401
    assert response.json()["message"] == "Authentication required"


def test_health_reports_the_database_and_the_events(client):
    response = client.get("/health")
    assert response.status_code == 503
    # No RABBITMQ_URL in the tests: no event consumer
    assert response.json() == {"status": "DOWN", "db": "DOWN", "events": "OFF"}


def test_every_answer_carries_a_request_id(client, auth_header):
    given = client.get("/notifications", headers={**auth_header("2"), "X-Request-ID": "abc-123"})
    assert given.headers["X-Request-ID"] == "abc-123"
    made = client.get("/notifications", headers={**auth_header("2"), "X-Request-ID": "bad id with spaces"})
    assert made.headers["X-Request-ID"] != "bad id with spaces" and len(made.headers["X-Request-ID"]) == 32


def test_a_message_that_is_not_an_event_goes_to_the_dead_letter_queue():
    assert events.process(b"not json") is False
    assert events.process(b'{"type": "exercise.assigned"}') is False


def test_the_consumer_keeps_retrying_while_the_broker_cannot_be_found(monkeypatch):
    consumer = events.Consumer("amqp://nambede:nambede@rabbitmq:5672/%2F")
    consumer.RECONNECT_SECONDS = 0.01
    attempts = []

    def connect(parameters):
        attempts.append(parameters)
        if len(attempts) == 3:
            consumer._stopping.set()
        raise socket.gaierror(-2, "Name or service not known")

    monkeypatch.setattr(events.pika, "BlockingConnection", connect)
    consumer.start()
    consumer._thread.join(timeout=5)

    assert len(attempts) == 3
