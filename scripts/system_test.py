#!/usr/bin/env python3
"""System test: drives the running system through the API Gateway, like a client, and checks that the services
work together, including the events that travel through RabbitMQ.

    python3 scripts/system_test.py                                 # gateway at http://localhost:8000/api
    python3 scripts/system_test.py --api http://nambede.dev.localhost/api

Every run creates its own lecturer, students and class (names end with a random tag), so it can run any number of
times next to the demo data. Exit code 0 when every check passed. Only the Python standard library is used.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

from demo_data import Gateway, login, read_env_admin

PASSWORD = "System@123"
#: Events go through the outbox (sent every 2 s) and RabbitMQ: allow a little time before calling it a failure
EVENT_TIMEOUT = 20.0
#: Notification Service looks for due dates once a minute
REMINDER_TIMEOUT = 90.0
#: The gateway keeps an "open session" answer 10 s
SESSION_TIMEOUT = 20.0

failures: list[str] = []


def check(ok: bool, text: str) -> bool:
    print(f"  {'✓' if ok else '✗'} {text}")
    if not ok:
        failures.append(text)
    return ok


def eventually(probe, timeout: float = EVENT_TIMEOUT):
    """Calls `probe` until it returns something truthy or the time is up; returns the last result."""
    deadline = time.monotonic() + timeout
    while True:
        result = probe()
        if result or time.monotonic() > deadline:
            return result
        time.sleep(0.5)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api", default="http://localhost:8000/api", help="gateway address (default %(default)s)")
    parser.add_argument("--admin-email")
    parser.add_argument("--admin-password")
    args = parser.parse_args()
    api = Gateway(args.api)
    env_email, env_password = read_env_admin()
    admin = login(api, args.admin_email or env_email, args.admin_password or env_password)
    if admin is None:
        sys.exit("Không đăng nhập được admin: kiểm tra ADMIN_EMAIL, ADMIN_PASSWORD")

    tag = uuid.uuid4().hex[:8]
    print(f"Kiểm thử hệ thống ở {args.api} (mã lần chạy {tag})")

    print("Chuẩn bị: giảng viên, 2 sinh viên, lớp, câu hỏi, bài tập")
    api.ok("POST", "/users", admin, body={"email": f"gv-{tag}@test.local", "password": PASSWORD, "fullName": f"GV {tag}", "role": "TEACHER"})
    teacher = login(api, f"gv-{tag}@test.local", PASSWORD)
    students = {}
    for name in ("sv1", "sv2"):
        payload = api.ok("POST", "/auth/register", body={"email": f"{name}-{tag}@test.local", "password": PASSWORD, "fullName": f"{name.upper()} {tag}"})
        students[name] = (payload["user"]["id"], payload["accessToken"])
    klass = api.ok("POST", "/classes", teacher, body={"name": f"Lớp kiểm thử {tag}"})
    for _, token in students.values():
        api.ok("POST", "/classes/join", token, body={"code": klass["code"]})
    topic = api.ok("POST", "/topics", teacher, body={"name": f"Chủ đề {tag}"})
    question = api.ok("POST", "/questions", teacher, body={
        "topicId": topic["id"], "content": f"Câu hỏi {tag}?", "optionA": "a", "optionB": "b", "optionC": "c", "optionD": "d", "correctOption": "B"})
    due = (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    exercise = api.ok("POST", "/exercises", teacher, body={"classId": klass["id"], "title": f"Bài {tag}", "dueAt": due, "questionIds": [question["id"]]})
    check(True, f"lớp {klass['code']}, bài tập {exercise['id']}")

    print("X-Request-ID: gateway trả lại mã của request")
    request = urllib.request.Request(f"{args.api}/classes", headers={"Authorization": f"Bearer {teacher}", "X-Request-ID": f"system-test-{tag}"})
    with urllib.request.urlopen(request, timeout=30) as response:
        json.load(response)
        check(response.headers.get("X-Request-ID") == f"system-test-{tag}", f"giữ mã system-test-{tag} (tìm trong log: docker compose logs | grep system-test-{tag})")

    print("exercise.assigned: sinh viên của lớp nhận thông báo bài tập mới")
    for name, (_, token) in students.items():
        def assigned_notice(token=token):
            items = api.ok("GET", "/notifications", token)["items"]
            return [item for item in items if item["kind"] == "EXERCISE_ASSIGNED" and item["link"] == f"/exercises/{exercise['id']}"]

        check(bool(eventually(assigned_notice)), f"{name} nhận \"Bài tập mới: Bài {tag}\"")

    print("exercise.submitted: nộp bài thì Learning Service cộng điểm qua RabbitMQ")
    sv1_id, sv1 = students["sv1"]
    attempt = api.ok("POST", f"/exercises/{exercise['id']}/start", sv1)
    api.ok("POST", f"/submissions/{attempt['id']}/answer", sv1, body={"exerciseQuestionId": attempt["questions"][0]["id"], "chosenOption": "B"})
    result = api.ok("POST", f"/submissions/{attempt['id']}/submit", sv1)
    check(result["status"] == "SUBMITTED" and float(result["score"]) == 10.0, "nộp bài, 10 điểm")

    def points_of_sv1():
        me = api.ok("GET", "/ranking/weekly?limit=0", sv1)["me"]
        return me if me and me["totalPoints"] >= 21 else None

    me = eventually(points_of_sv1)
    check(me is not None, "nhận 21 điểm hoạt động (20 + 1 câu đúng) mà Learning Service không gọi lại Exercise Service")
    check(eventually(lambda: api.ok("GET", "/streak", sv1)["currentStreak"] == 1), "streak 1 ngày")

    print("Nhắc hạn nộp: sinh viên chưa nộp được nhắc khi còn dưới 24 giờ (tác vụ chạy mỗi phút)")
    soon = (datetime.now(timezone.utc) + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    urgent = api.ok("POST", "/exercises", teacher, body={"classId": klass["id"], "title": f"Bài gấp {tag}", "dueAt": soon, "questionIds": [question["id"]]})
    sv2_id, sv2 = students["sv2"]

    def reminder_for_sv2():
        items = api.ok("GET", "/notifications", sv2)["items"]
        return [item for item in items if item["kind"] == "EXERCISE_DUE_SOON" and item["link"] == f"/exercises/{urgent['id']}"]

    check(bool(eventually(reminder_for_sv2, REMINDER_TIMEOUT)), f"sv2 nhận \"Sắp hết hạn: Bài gấp {tag}\"")

    print("user.deleted: xóa sinh viên thì Class, Learning và Notification Service dọn dữ liệu")
    status, _ = api.call("DELETE", f"/users/{sv1_id}", admin)
    check(status == 204, "admin xóa sv1")

    def sv1_left_class():
        ids = [row["studentId"] for row in api.ok("GET", f"/classes/{klass['id']}/students", teacher)]
        return sv1_id not in ids and students["sv2"][0] in ids

    check(eventually(sv1_left_class), "sv1 không còn trong lớp, sv2 vẫn còn")

    def sv1_off_ranking():
        entries = api.ok("GET", "/ranking/weekly?limit=50", teacher)["entries"]
        return all(entry["studentId"] != sv1_id for entry in entries)

    check(eventually(sv1_off_ranking), "sv1 không còn trên bảng xếp hạng")
    check(eventually(lambda: api.call("GET", "/streak", sv1)[0] == 401, SESSION_TIMEOUT), "token cũ của sv1 bị từ chối (401): tài khoản không còn")
    results = api.ok("GET", f"/exercises/{exercise['id']}/results", teacher)
    kept = [row for row in results["students"] if row["studentId"] == sv1_id]
    check(len(kept) == 1 and kept[0]["fullName"] is None, "bảng điểm vẫn giữ bài làm của sv1 (không còn họ tên)")

    print("Phiên đăng nhập: khóa tài khoản thì token đang dùng bị từ chối, không phải chờ hết hạn")
    check(api.call("GET", "/streak", sv2)[0] == 200, "sv2 dùng token bình thường")
    api.ok("PUT", f"/users/{sv2_id}/status", admin, body={"status": "LOCKED"})

    def sv2_refused():
        status, body = api.call("GET", "/streak", sv2)
        return body if status == 401 else None

    refused = eventually(sv2_refused, SESSION_TIMEOUT)
    check(bool(refused) and refused.get("message") == "Account is locked", "admin khóa sv2: token cũ bị 401 \"Account is locked\" trong vòng 10 giây")
    api.ok("PUT", f"/users/{sv2_id}/status", admin, body={"status": "ACTIVE"})
    sv2_again = login(api, f"sv2-{tag}@test.local", PASSWORD)
    check(sv2_again is not None and api.call("GET", "/streak", sv2_again)[0] == 200, "mở khóa, sv2 đăng nhập lại được")

    print()
    if failures:
        sys.exit(f"{len(failures)} kiểm tra không đạt: " + "; ".join(failures))
    print("Mọi kiểm tra đều đạt.")


if __name__ == "__main__":
    main()
