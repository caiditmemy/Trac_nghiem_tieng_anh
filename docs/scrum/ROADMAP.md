# Lộ trình NamBeDe: 4 sprint

NamBeDe là hệ thống học tập SOA cho sinh viên Trường Đại học Quy Nhơn (gateway FastAPI, các service Spring Boot và FastAPI, PostgreSQL riêng cho từng service, RabbitMQ, web React, ứng dụng Android). Dự án được chia thành **4 sprint, mỗi sprint 2 tuần** (tổng 8 tuần). Sau mỗi sprint hệ thống **chạy được và demo được**; sprint sau chỉ thêm, không làm hỏng sprint trước.

## Nhóm

| Thành viên | Vai trò Scrum | Phụ trách chính |
|---|---|---|
| Nam | Team lead / Scrum Master, đồng thời lập trình | **Trưởng nhóm backend**: toàn bộ Auth Service (đăng ký / đăng nhập, JWT RS256 và JWKS, quản lý người dùng và hồ sơ), API Gateway, hạ tầng (Docker Compose, Makefile, `.env`, `deploy.py`), CI, RabbitMQ và outbox, tích hợp giữa các service, review mọi pull request; trang **Admin** (`/admin`): quản lý người dùng, giám sát, các tính năng quản trị về sau |
| Tùng | Developer | **Giáo viên** (`/teacher`): tạo lớp, ngân hàng câu hỏi, giao bài, xem kết quả. Từ sprint 2, các endpoint mà trang giáo viên cần (theo thiết kế của Nam, Nam review). Sprint 1: web, đăng nhập / đăng ký / hồ sơ, hướng dẫn sử dụng |
| Tấn | Developer | **Sinh viên** (`/student`): vào lớp, làm và nộp bài, luyện tập, từ vựng, xếp hạng, thông báo. Từ sprint 2, các endpoint mà trang sinh viên cần (theo thiết kế của Nam, Nam review); ứng dụng Android cho sinh viên ở sprint 4. Sprint 1: phiên đăng nhập, route guard, test, tài liệu API |

Cách chia: **theo trang của vai trò** cho giao diện, còn backend do **Nam dẫn dắt**. Ở Sprint 1, Nam viết toàn bộ Auth Service, Gateway và hạ tầng; Tùng và Tấn làm frontend, test và tài liệu. Từ sprint 2, mỗi service mới do Nam chốt thiết kế (cấu trúc dự án, hợp đồng API, migration đầu tiên), sau đó Tùng và Tấn có thể cài đặt các endpoint mà trang của mình cần trong service đó, mỗi pull request đều do Nam review và phần dùng chung (gateway, hạ tầng, sự kiện, Auth Service) vẫn do Nam giữ. Các trang chung (đăng nhập, đăng ký, hồ sơ, route guard) do Tùng và Tấn giữ như ở Sprint 1. Địa chỉ web: `/admin`, `/teacher`, `/student`; sau đăng nhập người dùng được chuyển theo vai trò.

Nghi thức Scrum mỗi sprint: Sprint Planning (ngày 1), Daily Scrum 15 phút, Sprint Review và Retrospective (ngày 10). Mỗi story có Definition of Done chung: code đã được người khác review, test tự động chạy qua, chạy được bằng `docker compose`, cập nhật tài liệu.

## Tổng quan

| Sprint | Chủ đề | Sản phẩm demo |
|---|---|---|
| 1 | Nền tảng và xác thực | Đăng ký, đăng nhập, token RS256 kiểm tra qua JWKS, gateway, web khung với ba khu vực `/admin`, `/teacher`, `/student` |
| 2 | Class Service và Exercise Service (kèm ngân hàng câu hỏi) | Giảng viên tạo lớp, soạn câu hỏi, giao bài; sinh viên vào lớp, làm và nộp bài |
| 3 | Learning Service, Notification Service, sự kiện RabbitMQ | Luyện tập, từ vựng, xếp hạng tuần; điểm và thông báo đến qua sự kiện |
| 4 | Android, CI đầy đủ, hoàn thiện | Ứng dụng Android; pipeline CI và kiểm thử toàn hệ thống; tài liệu và giáo trình |

## Sprint 1: Nền tảng và xác thực (tuần 1 đến 2)

Chi tiết: [`SPRINT-1.md`](SPRINT-1.md). Đây là nhánh `sprint-1`.

- **Mục tiêu:** có một hệ thống nhỏ nhưng chạy thật từ đầu đến cuối: người dùng đăng ký, đăng nhập trên web và gọi được một API cần đăng nhập qua gateway.
- **Phạm vi:**
  - Hạ tầng: `docker-compose.yml` (PostgreSQL với `auth_db`, Auth Service, gateway, web), Makefile, `scripts/deploy.py`, `.env.example`, CI cho Auth Service, gateway, web.
  - Auth Service (Spring Boot): người dùng, đăng ký, đăng nhập, BCrypt, JWT RS256 và JWKS, khóa ký lưu trong database, `token_version` (`ver`) và `GET /auth/session`, tài khoản admin tạo sẵn, quản lý người dùng của admin, hồ sơ cá nhân.
  - Gateway (FastAPI): định tuyến `/api/auth`, `/api/users`, kiểm tra JWT bằng JWKS, kiểm tra phiên, `X-Request-ID`, Swagger chung.
  - Web (React): đăng nhập, đăng ký, chuyển hướng và bảo vệ route theo vai trò; `/admin` (Tổng quan, Người dùng, Tài khoản), `/teacher` và `/student` (Tổng quan khung, Tài khoản, placeholder Lớp học / Bài tập), khung giao diện sáng / tối.
- **Phân công chính:** Nam (53 giờ) giữ toàn bộ backend: Auth Service (đăng ký / đăng nhập, BCrypt, chặn đăng nhập sai, JWT RS256 + JWKS, `/auth/session`, API người dùng và hồ sơ, `AdminSeeder`, test, Dockerfile), Gateway, hạ tầng, CI, cộng trang Admin, tích hợp và review. Tùng (44 giờ): khung web, `LoginPage` / `RegisterPage` / `ProfilePage`, trang Giáo viên, `demo_data.py`, `docs/HUONG-DAN.md`, test component. Tấn (44 giờ): `AuthProvider`, `lib/api.ts`, route guard và test Vitest, trang Sinh viên, test gateway, `system_test.py`, `docs/API.md`, `web/readme.md`, lint và job `web` của CI.
- **Sản phẩm demo:** `make deploy`, đăng nhập ba tài khoản demo và thấy chuyển hướng `/admin`, `/teacher`, `/student`; đăng ký sinh viên; admin tạo giảng viên, khóa tài khoản và token cũ bị từ chối trong 10 giây; `curl` JWKS và endpoint có / không có token.

## Sprint 2: Class Service và Exercise Service (tuần 3 đến 4)

- **Mục tiêu:** hoàn thành luồng lớp học và bài tập, từ lúc giảng viên tạo lớp đến lúc sinh viên nhận điểm.
- **Phạm vi:**
  - Class Service (Spring Boot, `class_db`): tạo lớp, mã lớp 6 ký tự, sinh viên tham gia và rời lớp, giảng viên xóa sinh viên khỏi lớp; lấy họ tên từ Auth Service qua `GET /users/lookup`.
  - Exercise Service (Spring Boot, `exercise_db`): giao bài cho lớp với **bản sao** câu hỏi, làm bài, lưu từng đáp án, nộp bài, chấm điểm thang 10, kết quả cho giảng viên (điểm từng sinh viên, tỉ lệ đúng từng câu); kiểm tra sinh viên thuộc lớp bằng REST sang Class Service.
  - Ngân hàng câu hỏi: Learning Service (FastAPI, `learning_db`) bắt đầu từ phần chủ đề và câu hỏi trắc nghiệm dùng chung (tạo, sửa, xóa, nhập từ Excel / CSV); Exercise Service lấy câu hỏi từ đây qua `GET /questions/{id}` để sao chép khi giao bài. Luyện tập, từ vựng, xếp hạng của Learning Service làm ở sprint 3.
  - Gateway: thêm tiền tố `/api/classes`, `/api/exercises`, `/api/submissions`, `/api/topics`, `/api/questions`, dashboard gộp dữ liệu (BFF) cho sinh viên; thêm database `class_db`, `exercise_db`, `learning_db` vào Compose.
  - Web: giáo viên (`/teacher/classes`, `/teacher/questions`, `/teacher/exercises`, kết quả); sinh viên (`/student/classes`, `/student/exercises`, làm bài); admin xem và xóa mọi lớp (`/admin/classes`). Tổng quan từng vai trò có số lớp và bài tập.
- **Phân công chính (Nam dẫn dắt backend; Tùng và Tấn cài đặt endpoint cho trang của mình dưới sự review của Nam):** Nam: khung và hợp đồng API của Class Service, Exercise Service, Learning Service, endpoint dùng chung (`GET /users/lookup`, kiểm tra thành viên lớp), admin quản lý lớp, gateway (tiền tố mới, BFF), Compose và database mới, review, test tích hợp. Tùng: trang giáo viên tạo lớp, ngân hàng câu hỏi, giao bài, xem kết quả, cùng các endpoint tương ứng (tạo lớp, phần câu hỏi của Learning Service, giao bài, kết quả). Tấn: trang sinh viên vào lớp, làm bài, nộp bài, cùng các endpoint tương ứng (tham gia lớp, làm bài và chấm điểm).
- **Sản phẩm demo:** giảng viên tạo lớp "Tiếng Anh 10A1", sinh viên vào lớp bằng mã, giảng viên giao bài, sinh viên làm và nộp, thấy điểm và đáp án ngay; sửa câu hỏi gốc không đổi điểm đã chấm.

## Sprint 3: Learning Service, Notification Service và sự kiện (tuần 5 đến 6)

- **Mục tiêu:** phần học tập của sinh viên và giao tiếp bất đồng bộ giữa các service.
- **Phạm vi:**
  - Learning Service (tiếp tục từ sprint 2): luyện tập ngẫu nhiên hoặc theo chủ đề (FREE 20 câu, VIP 50 câu, hỏi Auth Service qua `GET /users/{id}/account-type`), sổ từ vựng, chuỗi ngày học (streak), điểm hoạt động, bảng xếp hạng tuần.
  - Notification Service (FastAPI, `notification_db`): thông báo bài tập mới, nhắc bài sắp hết hạn; chỉ nhận sự kiện.
  - RabbitMQ và outbox: bảng `outbox_events` ở Auth Service và Exercise Service, `OutboxPublisher`, các sự kiện `exercise.assigned`, `exercise.submitted`, `user.deleted`, dead-letter queue. Nộp bài thì Learning Service cộng điểm qua sự kiện; xóa người dùng thì các service dọn dữ liệu.
  - Web: sinh viên có `/student/practice`, `/student/vocabulary`, `/student/leaderboard`, chuông thông báo; giáo viên và admin xem bảng xếp hạng; admin theo dõi thông báo và sự kiện lỗi.
- **Phân công chính:** Nam: thiết kế sự kiện và dead-letter queue, RabbitMQ trong Compose, outbox ở Auth Service, `user.deleted`, gateway, `X-Request-ID` đi qua sự kiện, trang admin theo dõi, review. Tấn: Luyện tập, Từ vựng, Xếp hạng, thông báo của sinh viên (endpoint trong Learning Service và Notification Service mà các trang này cần, dưới sự review của Nam). Tùng: phần giáo viên trong sự kiện (`exercise.assigned`, nhắc hạn, bảng xếp hạng lớp), outbox ở Exercise Service, dưới sự review của Nam.
- **Sản phẩm demo:** sinh viên luyện tập và lên bảng xếp hạng; nộp bài thì điểm đến Learning Service không cần gọi lại; tắt Learning Service rồi nộp bài, bật lại thì điểm vẫn đến (nhờ outbox); chuông báo "Bài tập mới".

## Sprint 4: Android, CI đầy đủ và hoàn thiện (tuần 7 đến 8)

- **Mục tiêu:** đưa hệ thống đến trạng thái bàn giao: ứng dụng di động, kiểm thử tự động toàn hệ thống, tài liệu đầy đủ.
- **Phạm vi:**
  - Ứng dụng Android (Kotlin, Jetpack Compose, Retrofit) cho sinh viên: đăng nhập, Tổng quan, lớp, bài tập và làm bài, luyện tập, từ vựng, xếp hạng, thông báo, Tài khoản; gọi cùng gateway và JWT; test đơn vị và ảnh chụp màn hình (Paparazzi); `make android`, `make smoke`.
  - CI đầy đủ trên GitLab: job cho mọi service, web, Android, và `system-test` chạy cả hệ thống bằng Docker-in-Docker (`scripts/system_test.py`, `scripts/demo_data.py` dữ liệu demo đầy đủ).
  - Hardening: giới hạn tần suất (rate limit) ở gateway, `X-Request-ID` đi xuyên cả sự kiện RabbitMQ, rà soát cổng và cấu hình, kiểm tra lỗi 502 khi service tắt; xem lại phần chặn đăng nhập sai và giới hạn mật khẩu 72 byte đã có từ sprint 1.
  - Tài liệu: `docs/API.md`, `docs/HUONG-DAN.md`, README từng service, giáo trình học SOA qua dự án (`docs/giao-trinh/`).
- **Phân công chính:** Tấn: ứng dụng Android cho sinh viên (đăng nhập, lớp, bài tập, luyện tập, từ vựng, xếp hạng, thông báo). Tùng: hoàn thiện web giáo viên (`/teacher`) và hardening các endpoint giáo viên; màn hình Android cho giáo viên (xem kết quả, thông báo) nếu còn thời gian. Nam: CI, system test, rate limit ở gateway, hardening Auth Service, trang admin hoàn thiện, tài liệu, giáo trình, review.
- **Sản phẩm demo:** `make deploy` dựng cả hệ thống và mở app trên máy ảo; sinh viên làm bài trên Android, điểm hiện trên web; pipeline CI xanh; bảo vệ đồ án với kịch bản demo trong `docs/HUONG-DAN.md`.

## Rủi ro chung

| Rủi ro | Cách giảm |
|---|---|
| Sprint 3 nhiều việc nhất (hai service mới và sự kiện) | Làm Learning Service trước, Notification Service sau; sự kiện `user.deleted` có thể lùi sang sprint 4 nếu trễ |
| Android phụ thuộc API ổn định | API đã chốt từ sprint 2 và 3; Android dùng chung gateway với web |
| Build chậm trên máy yếu | Đặt `SKIP_TESTS=true` khi build Docker, CI chạy test riêng |
