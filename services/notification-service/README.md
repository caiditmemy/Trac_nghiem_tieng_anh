# Notification Service (FastAPI)

Thông báo cho sinh viên: có bài tập mới, bài tập sắp hết hạn mà chưa nộp.

- Cổng `8085`, database `notification_db` (bảng `notifications`, `deadlines`). Schema do Alembic quản lý trong `alembic/versions`, chạy tự động khi container khởi động. Volume PostgreSQL tạo trước Phase 11 chưa có `notification_db`: service tự tạo khi khởi động (`ensure_db.py`).
- Swagger riêng: http://localhost:8085/docs. Gọi qua gateway thì dùng Swagger chung ở http://localhost:8000/docs.
- Service **không gọi service nào**: mọi dữ liệu đến từ sự kiện RabbitMQ (queue `notification-service.events`):
  - `exercise.assigned` (Exercise Service, khi giảng viên giao bài): mỗi sinh viên của lớp nhận thông báo "Bài tập mới", và hạn nộp được ghi lại để nhắc. Sự kiện mang sẵn danh sách sinh viên, vì service không có token để tự hỏi Class Service.
  - `exercise.submitted`: sinh viên đã nộp thì không bị nhắc nữa.
  - `user.deleted`: xóa thông báo và hạn nộp của người đó.
- Nhắc hạn nộp: một tác vụ nền chạy mỗi phút (`REMINDER_INTERVAL_SECONDS`), gửi "Sắp hết hạn" cho sinh viên chưa nộp khi còn dưới 24 giờ (`REMINDER_HOURS`), mỗi bài một lần. Hạn nộp đã qua một ngày thì được xóa.
- Sinh viên vào lớp **sau** khi bài được giao không nhận thông báo và không được nhắc cho bài đó (service chỉ biết danh sách sinh viên lúc giao bài).
- Nhận trùng sự kiện không tạo thông báo trùng: mỗi thông báo có `source_key` riêng (`ASSIGNED:<bài>:<sinh viên>`, `DUE:<bài>:<sinh viên>`).
- Token được kiểm tra bằng khóa công khai của Auth Service (RS256, `JWKS_URL`, đọc một lần rồi giữ trong bộ nhớ); service không giữ bí mật nào nên không tự tạo được token. Chưa lấy được khóa: 502.
- Mỗi request có `X-Request-ID` (nhận từ gateway, hoặc tự tạo), trả lại trong header và ghi trên mọi dòng log; sự kiện mang `requestId` của request đã gây ra nó.
- `GET /health` trả 503 khi không kết nối được database; trường `events` là `UP`, `DOWN` hoặc `OFF` (không đặt `RABBITMQ_URL`).

## API

| Method | Path | Ai được gọi | Mô tả |
|---|---|---|---|
| GET | `/notifications?limit=20` | mọi vai trò | `{unread, items: [{id, kind, title, body, link, createdAt, read}]}`, mới nhất trước |
| POST | `/notifications/{id}/read` | chủ thông báo | Đánh dấu đã đọc, 204. Thông báo của người khác: 404 |
| POST | `/notifications/read-all` | mọi vai trò | Đánh dấu mọi thông báo của mình đã đọc, 204 |

`kind` là `EXERCISE_ASSIGNED` hoặc `EXERCISE_DUE_SOON`; `link` là trang web cần mở, ví dụ `/exercises/4`.

Ai dùng: chuông trên web (`web/src/components/layout/NotificationBell.tsx`) và chuông trên ứng dụng Android (`android/.../ui/notifications`), cả hai qua gateway, mỗi phút hỏi lại một lần. Android đổi `link` `/exercises/<id>` thành màn Làm bài tập của bài đó.

## Chạy và test

Từ thư mục gốc của repo:

```bash
docker compose up -d --build notification-service
```

Test không cần PostgreSQL hay RabbitMQ (SQLite trong bộ nhớ, sự kiện được đưa thẳng vào `events.handle`):

```bash
cd services/notification-service
uv run pytest
```
