# NamBeDe

Ứng dụng học tập cho sinh viên Trường Đại học Quy Nhơn, xây dựng theo kiến trúc **SOA (Service-Oriented Architecture)** với **FastAPI** và **Spring Boot**: mỗi service có database riêng, Web chỉ giao tiếp qua một API Gateway.

Dự án được thực hiện theo **Scrum, 4 sprint, mỗi sprint 2 tuần**. Nhánh này là kết quả của **Sprint 1: nền tảng và xác thực**.

- Lộ trình 4 sprint: [`docs/scrum/ROADMAP.md`](docs/scrum/ROADMAP.md)
- Kế hoạch và kết quả Sprint 1: [`docs/scrum/SPRINT-1.md`](docs/scrum/SPRINT-1.md)
- [Hướng dẫn cài đặt, demo và kiểm thử](docs/HUONG-DAN.md), [danh sách API](docs/API.md)

## Sprint 1 làm được gì

- **Đăng ký và đăng nhập:** sinh viên tự đăng ký; giảng viên và admin do admin tạo. Mật khẩu băm BCrypt, đăng nhập sai 5 lần trong 5 phút thì bị chặn một lúc (429).
- **JWT RS256 và JWKS:** chỉ Auth Service ký token (khóa RSA tự tạo lần đầu, lưu trong `auth_db`); khóa công khai ở `GET /.well-known/jwks.json`. Token có claim `ver`: admin khóa tài khoản hay đổi vai trò thì token cũ hết dùng được trong vòng 10 giây (`GET /auth/session`).
- **API Gateway:** điểm vào duy nhất `/api/...`, kiểm tra JWT, chuyển request tới Auth Service, gán `X-Request-ID`, Swagger chung ở `/docs`. Auth Service không truy cập được thì trả 502.
- **Quản lý người dùng** cho admin: tạo, khóa / mở khóa, đổi vai trò, gói FREE / VIP, xóa. Mọi người dùng tự đổi họ tên, mật khẩu.
- **Web (React), chia theo trang của từng vai trò:** đăng nhập và đăng ký chung; sau đó (và ở `/`) người dùng được chuyển theo vai trò, mở khu vực của vai trò khác thì bị đưa về khu vực của mình.

  | Vai trò | Các trang | Bố cục |
  |---|---|---|
  | Chung | `/login`, `/register` | công khai |
  | Quản trị viên | `/admin`, `/admin/users`, `/admin/profile` | thanh bên |
  | Giảng viên | `/teacher`, `/teacher/profile`, `/teacher/classes`, `/teacher/exercises` | thanh trên cùng |
  | Sinh viên | `/student`, `/student/profile`, `/student/classes`, `/student/exercises` | thanh trên cùng |

  Trang lớp học và bài tập mới là placeholder "Sắp có ở Sprint 2". Công việc Sprint 1 chia như sau: Nam (team lead) giữ toàn bộ backend (Auth Service, gateway, JWT/JWKS, hạ tầng, CI) và trang Admin; Tùng và Tấn làm frontend, test và tài liệu, mỗi người một khu vực trang: Tùng trang Giảng viên cùng đăng nhập / đăng ký / hồ sơ và khung web, Tấn trang Sinh viên cùng route guard theo vai trò, test gateway và tài liệu API. Chi tiết ở [`docs/scrum/SPRINT-1.md`](docs/scrum/SPRINT-1.md).
- **Hạ tầng:** `docker-compose.yml` (PostgreSQL, Auth Service, gateway, web), `Makefile` và `scripts/deploy.py` dựng bằng một lệnh, CI trên GitLab.

## Kiến trúc của Sprint 1

```text
          Web (React)
   http://nambede.dev.localhost
               │
               ▼
     ┌─────────────────────┐
     │   FastAPI Gateway   │  :8000  kiểm tra JWT (JWKS), hỏi phiên còn mở không, X-Request-ID
     └──────────┬──────────┘
                ▼
          Auth Service          Spring Boot :8081
                │
             auth_db            PostgreSQL 17 :5432
```

| Thành phần | Công nghệ | Cổng | Database | Thư mục |
|---|---|---|---|---|
| Web | React 19 + Vite, nginx | 80 | | `web` |
| Gateway | FastAPI | 8000 | | `services/gateway` |
| Auth Service | Spring Boot 4 | 8081 | `auth_db` | `services/auth-service` |
| PostgreSQL | PostgreSQL 17 | 5432 | `auth_db` | `infra/postgres/init` |

Nguyên tắc:

- Client chỉ gọi gateway. Gateway chuyển `/api/auth/*` và `/api/users/*` tới Auth Service.
- Mỗi service chỉ đọc database của chính nó. Cần dữ liệu của service khác thì gọi REST API của service đó.
- JWT ký **RS256** chỉ ở Auth Service; gateway kiểm tra bằng khóa công khai, nên không nơi nào khác tự tạo được token.
- Lỗi có chung dạng `{"status", "error", "message", "path"}`.

## Chạy hệ thống

Cần **Docker** và **Python 3.9 trở lên** (Java, Maven, Node chạy trong container). Máy không có `make` thì dùng `python3 scripts/deploy.py <lệnh>`.

| | macOS, Linux | Windows |
|---|---|---|
| 1. Cài môi trường (máy mới, một lần) | `make install env` | `scripts\install.cmd` |
| 2. Kiểm tra đủ để deploy chưa | `make status` | `py scripts\deploy.py status` |
| 3. Dựng hệ thống và tạo tài khoản demo | `make deploy` | `py scripts\deploy.py` |

Làm tay, không cần Python:

```bash
cp .env.example .env          # không có bí mật nào phải tạo: Auth Service tự tạo khóa ký token
docker compose up -d --build  # lần đầu mất vài phút
docker compose ps             # chờ tất cả "healthy"
```

- Web: **http://nambede.dev.localhost** (hoặc http://localhost). Cổng 80 bận thì đổi `WEB_PORT` trong `.env`.
- Swagger chung: http://localhost:8000/docs. Đăng nhập ở mục Auth Service rồi bấm **Authorize**.
- Tài khoản demo (`make seed` hoặc `make deploy` tạo; admin có sẵn):

| Vai trò | Tài khoản | Mật khẩu |
|---|---|---|
| Quản trị viên | `admin@nambede.local` | `Admin@123` |
| Giảng viên | `teacher1@nambede.local` | `Teacher@123` |
| Sinh viên | `student1@nambede.local` | `Student@123` |

Chạy không cần Docker cho các service (cần PostgreSQL trên máy với database `auth_db`, user và mật khẩu `nambede`): `./mvnw spring-boot:run` trong `services/auth-service`, `uv run uvicorn gateway.main:app --reload --port 8000` trong `services/gateway`, `npm run dev` trong `web`. Chi tiết trong [`docs/scrum/SPRINT-1.md`](docs/scrum/SPRINT-1.md#cách-chạy).

## Kiểm tra nhanh bằng curl

```bash
G=http://localhost:8000/api
curl -s http://localhost:8081/.well-known/jwks.json                 # khóa công khai RS256
TOKEN=$(curl -s -X POST $G/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"admin@nambede.local","password":"Admin@123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["accessToken"])')
curl -s -i $G/users/me | head -1                                     # 401: thiếu token
curl -s $G/users/me -H "Authorization: Bearer $TOKEN"                # 200: thông tin admin

curl -s -X POST $G/auth/register -H 'Content-Type: application/json' \
  -d '{"email":"hs1@nambede.local","password":"Student@123","fullName":"Nguyễn Văn A"}'
STOKEN=$(curl -s -X POST $G/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"hs1@nambede.local","password":"Student@123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["accessToken"])')
curl -s -i $G/users -H "Authorization: Bearer $STOKEN" | head -1    # 403: sinh viên không quản lý người dùng

docker compose stop auth-service
curl -s -i $G/users/me -H "Authorization: Bearer $STOKEN" | head -1  # 502: auth-service is unavailable
docker compose start auth-service
```

## Phát triển

| Việc | Lệnh |
|---|---|
| Build lại một service | `docker compose up -d --build auth-service` |
| Xem log | `docker compose logs -f gateway` |
| Lần theo một request | `docker compose logs \| grep <X-Request-ID>` (mã nằm trong header trả về của gateway) |
| Build Java nhanh, bỏ test | đặt `SKIP_TESTS=true` trong `.env` |
| Test Auth Service | `cd services/auth-service && ./mvnw verify` (hoặc trong container, xem README của service) |
| Test gateway | `cd services/gateway && uv run pytest` |
| Test web | `cd web && npm test` (Vitest), `npm run build`, `npm run lint` |
| Kiểm thử toàn hệ thống (đang chạy) | `python3 scripts/system_test.py` |
| Giao diện với hot reload | `cd web && npm run dev` (http://localhost:5173) |
| Tạo tài khoản demo | `make seed` |
| Xóa toàn bộ dữ liệu | `docker compose down -v` |

**CI**: `.gitlab-ci.yml` có 4 job: `auth-service` (Maven `verify`), `gateway` (`pytest`), `web` (lint, unit test, build) và `system-test` (dựng hệ thống bằng Docker-in-Docker rồi chạy `scripts/system_test.py`; cần runner cho phép `privileged`). Mỗi job chỉ chạy khi thư mục của nó thay đổi.

## Các sprint sau

| Sprint | Nội dung |
|---|---|
| 1 (nhánh này) | Hạ tầng Docker, Auth Service, JWT RS256 + JWKS, Gateway, web đăng nhập / đăng ký và khung giao diện |
| 2 | Class Service và Exercise Service: lớp học, ngân hàng câu hỏi, giao bài, nộp bài, chấm điểm; các trang web tương ứng |
| 3 | Learning Service (luyện tập, từ vựng, streak, xếp hạng), Notification Service, sự kiện qua RabbitMQ (outbox) |
| 4 | Ứng dụng Android, CI đầy đủ và kiểm thử hệ thống, hoàn thiện (hardening, tài liệu, giáo trình) |

Chi tiết từng sprint: [`docs/scrum/ROADMAP.md`](docs/scrum/ROADMAP.md).
