# Bài 9. Dữ liệu trong hệ thống SOA

## Mục tiêu

- Biết mỗi service giữ những bảng nào và vì sao không service nào đọc bảng của service khác.
- Hiểu cái giá của việc tách database: không có khóa ngoại chéo, không có transaction chung, dữ liệu lặp có chủ đích.
- Biết cách dự án giữ dữ liệu đúng: ràng buộc trong database, khóa idempotent, xử lý sau commit.
- Dùng được migration (Flyway, Alembic) và đọc được dữ liệu bằng `psql`.

## 1. Một máy chủ, mỗi service một database

```sql
-- infra/postgres/init/01-create-databases.sql
-- Runs only on the first start of an empty data volume.
-- One database per service: no service reads another service's tables.
CREATE DATABASE auth_db;
CREATE DATABASE class_db;
CREATE DATABASE exercise_db;
CREATE DATABASE learning_db;
-- Phase 11. A volume made before it has no notification_db: notification-service then creates it on start.
CREATE DATABASE notification_db;
```

Chạy chung một máy chủ PostgreSQL cho gọn lúc học. Ranh giới nằm ở **database**: mỗi service chỉ có địa chỉ database của mình, không có cách nào join sang database khác. Lên môi trường thật có thể tách mỗi database ra máy chủ riêng mà không sửa dòng code nào.

File này chỉ chạy **lần đầu**, khi volume dữ liệu còn trống. Muốn chạy lại thì `docker compose down -v` (mất hết dữ liệu). Vì vậy khi thêm một service mới vào hệ thống đang có dữ liệu, dòng `CREATE DATABASE` mới không tự chạy. Notification Service (Phase 11) xử lý bằng cách tự tạo database của mình khi khởi động (`ensure_db.py`: nối vào database `postgres`, tạo `notification_db` nếu chưa có), rồi mới chạy migration.

## 2. Ai giữ bảng nào

| Database | Bảng | Ghi chú |
|---|---|---|
| `auth_db` | `users`, `outbox_events` | Email duy nhất, `password_hash` (bcrypt), `role`, `status`, `account_type`; `outbox_events` giữ sự kiện `user.deleted` chờ gửi |
| `class_db` | `classes`, `class_students` | Mã lớp duy nhất; khóa chính `(class_id, student_id)` |
| `exercise_db` | `exercises`, `exercise_questions`, `submissions`, `submission_answers`, `outbox_events` | `exercise_questions` là bản sao câu hỏi; mỗi sinh viên một bài làm cho mỗi bài tập; `outbox_events` giữ sự kiện chờ gửi |
| `learning_db` | `topics`, `questions`, `practice_sessions`, `practice_answers`, `vocabularies`, `student_streak`, `student_points` | `practice_answers` là bản sao câu hỏi của lượt luyện tập |
| `notification_db` | `notifications`, `deadlines` | `deadlines` là bản sao hạn nộp lấy từ sự kiện `exercise.assigned`, để nhắc mà không phải hỏi Exercise Service |

## 3. Tham chiếu chéo không có khóa ngoại

`class_students.student_id = 2` trỏ tới người dùng id 2 của `auth_db`, nhưng PostgreSQL không biết điều đó: hai bảng ở hai database khác nhau.

```mermaid
flowchart LR
    users["auth_db.users<br/>id"]
    classes["class_db.classes<br/>teacher_id"]
    members["class_db.class_students<br/>student_id"]
    exercises["exercise_db.exercises<br/>class_id, teacher_id"]
    subs["exercise_db.submissions<br/>student_id"]
    eq["exercise_db.exercise_questions<br/>source_question_id"]
    q["learning_db.questions<br/>id"]
    pts["learning_db.student_points<br/>student_id"]
    classes -. "chỉ là con số" .-> users
    members -.-> users
    exercises -.-> classes
    subs -.-> users
    eq -. "tham khảo" .-> q
    pts -.-> users
```

Hệ quả:

- Không gì ngăn lưu một `student_id` không tồn tại. Dự án kiểm tra bằng **API** ở thời điểm cần: Exercise Service hỏi Class Service trước khi cho mở bài.
- **Xóa một người dùng** ở Auth Service không thể xóa thẳng dữ liệu ở database khác. Từ Phase 10, Auth Service phát sự kiện `user.deleted` (bài 8, mục 7) và mỗi service tự quyết phần của mình: Class Service cho sinh viên đó rời mọi lớp; Learning Service xóa lượt luyện tập, từ vựng, streak, điểm, nên bảng xếp hạng không còn người đó; Exercise Service **giữ** bài làm, vì bài làm chỉ chứa mã số (không có thông tin cá nhân) và giữ lại thì điểm trung bình, tỉ lệ đúng của bài tập không đổi. Trên bảng điểm, bài làm đó hiện như của một sinh viên đã rời lớp, không có họ tên.
- Câu hỏi được một giảng viên đã bị xóa soạn vẫn ở lại ngân hàng câu hỏi dùng chung; lớp của giảng viên đó cũng được giữ, admin vẫn thấy (không có tên giảng viên).

Bên trong **một** database thì dự án dùng khóa ngoại bình thường: `class_students.class_id` tham chiếu `classes(id)` với `ON DELETE CASCADE`, xóa lớp là xóa luôn danh sách sinh viên.

## 4. Dữ liệu lặp có chủ đích

| Bản sao | Ở đâu | Vì sao |
|---|---|---|
| Nội dung, đáp án câu hỏi | `exercise_questions` | Sửa ngân hàng không đổi bài đã giao và điểm đã chấm (bài 5) |
| Nội dung, đáp án câu hỏi | `practice_answers` | Lượt luyện tập chấm theo đúng câu đã hỏi |
| Tên chủ đề | `practice_sessions.topic_name` | Đổi tên hay xóa chủ đề, lịch sử luyện tập vẫn đọc được |

Trong một database thiết kế chuẩn, ta tránh lặp dữ liệu. Giữa các service, lặp dữ liệu thường là cách để mỗi service **tự đứng được** và để lịch sử không bị thay đổi ngầm.

## 5. Giữ dữ liệu đúng khi không có transaction chung

Nộp bài (`exercise_db`) và cộng điểm (`learning_db`) không thể nằm trong một transaction. Dự án dùng ba công cụ:

1. **Làm việc chính trước, việc phụ sau commit**: bài nộp được lưu và commit xong mới báo điểm (`AFTER_COMMIT`, bài 5). Bài nộp không bao giờ mất; cùng lắm là thiếu điểm.
2. **Khóa idempotent**: `student_points.source_key` là duy nhất (`EXERCISE:50`, `PRACTICE:12`), nên báo lại bao nhiêu lần cũng chỉ cộng một lần.
3. **Ràng buộc trong database làm lưới an toàn**: code đã kiểm tra "đã tham gia lớp chưa", "đã có bài làm chưa", nhưng hai request đến cùng lúc vẫn có thể lọt qua; `PRIMARY KEY (class_id, student_id)`, `UNIQUE (exercise_id, student_id)` chặn nốt, và lỗi đó được đổi thành 409.

## 6. Migration

| | Spring Boot (Auth, Class, Exercise) | FastAPI (Learning) |
|---|---|---|
| Công cụ | Flyway | Alembic |
| File | `src/main/resources/db/migration/V1__init.sql`, `V2__...sql` | `alembic/versions/0001_baseline.py`, `0002_...`, `0003_...` |
| Chạy khi | Service khởi động | Container khởi động: `alembic upgrade head && uvicorn ...` |
| Ghi nhớ đã chạy | Bảng `flyway_schema_history` | Bảng `alembic_version` |
| Kiểm tra code khớp bảng | Hibernate `ddl-auto: validate` | `alembic check` |

Quy tắc: **không sửa migration đã chạy**. Muốn đổi bảng thì thêm file mới (`V2__exercise_flow.sql` là ví dụ: bỏ cột, thêm cột, đổi ràng buộc trên bảng đã có dữ liệu).

## 7. Thời gian

- Mọi cột thời gian là `TIMESTAMPTZ`, lưu một thời điểm tuyệt đối; JSON trả về dạng ISO UTC, ví dụ `"2026-10-01T08:03:26.200456Z"`.
- Nghiệp vụ theo **ngày** dùng giờ Việt Nam: một ngày học trong streak, tuần xếp hạng thứ Hai đến Chủ nhật (`clock.py` của Learning Service).
- Client tự đổi sang giờ địa phương khi hiển thị.

## 8. Xem dữ liệu bằng psql

```bash
docker compose exec postgres psql -U nambede -d class_db
```

```sql
\dt                                         -- danh sách bảng
SELECT id, name, code, teacher_id FROM classes;
SELECT * FROM class_students;
SELECT version, description, installed_on FROM flyway_schema_history;
\c learning_db                              -- chuyển sang database khác
SELECT student_id, SUM(points) FROM student_points GROUP BY student_id ORDER BY 2 DESC;
SELECT * FROM alembic_version;
\q
```

Chỉ đọc để học. Sửa dữ liệu bằng tay trong database dễ làm hỏng các quy tắc mà service đang giữ; muốn sửa thì đi qua API.

## Thực hành

1. Dùng `psql`, viết câu SQL đếm số sinh viên của từng lớp trong `class_db`. So với `studentCount` mà `GET /api/classes` trả về.
2. Trong `exercise_db`, tìm bài làm đã nộp có điểm cao nhất của bài "Bài 1". Bạn có lấy được họ tên sinh viên bằng SQL không? Vì sao?
3. **Dọn dữ liệu khi xóa người dùng**: đăng nhập admin, tạo một sinh viên mới, cho sinh viên đó tham gia lớp Tiếng Anh 10A1, luyện tập một lượt và nộp một bài tập. Admin xóa sinh viên đó. Xem danh sách sinh viên của lớp (web giảng viên), bảng xếp hạng tuần và bảng điểm của bài tập: thấy gì? Kiểm tra `class_db` và `learning_db` còn dòng nào của sinh viên đó không. Bài làm trong `exercise_db` thì sao, và vì sao lại thế?
4. Đọc `V2__exercise_flow.sql`. Nếu thay vào đó ta sửa thẳng `V1__init.sql` trên một máy đã chạy V1 rồi, điều gì xảy ra khi khởi động lại Exercise Service?

## Câu hỏi ôn tập

1. Vì sao không đặt khóa ngoại từ `class_students.student_id` sang `users.id`?
2. Nêu ba loại dữ liệu được cố ý chép lặp và lý do.
3. Vì sao nộp bài và cộng điểm không thể nằm trong một transaction? Dự án giữ dữ liệu đúng bằng những cách nào?
4. Khi xóa một người dùng, mỗi service dọn phần của mình thế nào? Vì sao Exercise Service giữ lại bài làm?
