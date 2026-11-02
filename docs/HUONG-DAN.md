# Hướng dẫn NamBeDe (Sprint 1)

NamBeDe là hệ thống học tập cho sinh viên Trường Đại học Quy Nhơn, xây dựng theo kiến trúc **SOA (Service-Oriented Architecture)**. Dự án được thực hiện theo Scrum, 4 sprint ([`docs/scrum/ROADMAP.md`](scrum/ROADMAP.md)). Nhánh này là kết quả của **Sprint 1: nền tảng và xác thực** ([`docs/scrum/SPRINT-1.md`](scrum/SPRINT-1.md)): đăng ký, đăng nhập, JWT RS256 với JWKS, API Gateway, giao diện khung và hạ tầng Docker. Lớp học, bài tập, luyện tập... được thêm ở các sprint sau.

Tài liệu này hướng dẫn cài đặt, chạy, demo và kiểm thử những gì Sprint 1 đã có. Danh sách API nằm ở [`docs/API.md`](API.md). Phân công Sprint 1: Nam giữ toàn bộ backend (Auth Service, gateway, hạ tầng, CI) và trang Admin; Tùng và Tấn làm frontend, test và tài liệu (Tùng viết tài liệu hướng dẫn này, Tấn viết `docs/API.md`).

## Mục lục

1. [Chức năng](#1-chức-năng)
2. [Kiến trúc](#2-kiến-trúc)
3. [Cài đặt và chạy](#3-cài-đặt-và-chạy)
4. [Vai trò và quyền](#4-vai-trò-và-quyền)
5. [Kịch bản demo trên web](#5-kịch-bản-demo-trên-web)
6. [Kiểm thử](#6-kiểm-thử)
7. [Cấu trúc thư mục](#7-cấu-trúc-thư-mục)
8. [Xử lý sự cố](#8-xử-lý-sự-cố)

---

## 1. Chức năng

| Vai trò | Làm được gì ở Sprint 1 |
|---|---|
| Quản trị viên | Đăng nhập, vào `/admin`; xem số người dùng trên trang Tổng quan; `/admin/users`: tạo tài khoản giảng viên, admin; khóa, mở khóa, xóa tài khoản; đổi vai trò, chuyển gói FREE / VIP |
| Giảng viên | Đăng nhập bằng tài khoản do admin tạo, vào `/teacher`; xem trang Tổng quan khung, hồ sơ; Lớp học, Bài tập là placeholder "Sắp có ở Sprint 2" |
| Sinh viên | Tự đăng ký; đăng nhập, vào `/student`; xem trang Tổng quan khung, hồ sơ; Lớp của tôi, Bài tập là placeholder "Sắp có ở Sprint 2" |
| Mọi người | Chuyển hướng theo vai trò sau đăng nhập (`/admin`, `/teacher`, `/student`), mở trang của vai trò khác thì bị đưa về trang của mình; đổi họ tên, đổi mật khẩu của mình; giao diện sáng / tối, dùng tốt trên điện thoại |

---

## 2. Kiến trúc

```text
          Web (React)
   http://nambede.dev.localhost
               │
               ▼
     ┌─────────────────────┐
     │   FastAPI Gateway   │  :8000  kiểm tra JWT (JWKS), hỏi phiên còn mở không, định tuyến, X-Request-ID
     └──────────┬──────────┘
                ▼
          Auth Service            Spring Boot :8081
                │
             auth_db              PostgreSQL 17 :5432
```

| Thành phần | Công nghệ | Cổng | Database | Phụ trách |
|---|---|---|---|---|
| Web | React 19, Vite, Tailwind CSS 4, shadcn/ui; nginx | 80 | | Giao diện cho mọi vai trò |
| Gateway | FastAPI (Python 3.12) | 8000 | | Điểm vào duy nhất: kiểm tra JWT, định tuyến |
| Auth Service | Spring Boot 4 (Java 17) | 8081 | `auth_db` | Người dùng, đăng nhập, JWT RS256 và JWKS, vai trò, trạng thái, gói FREE / VIP |
| PostgreSQL | PostgreSQL 17 | 5432 | `auth_db` | Một máy chủ, mỗi service một database riêng |

### Nguyên tắc

- **Client chỉ gọi gateway.** Web gọi `/api/...`; gateway chuyển tới service phụ trách.
- **Mỗi service một database.** Không service nào đọc bảng của service khác. Cần dữ liệu thì gọi REST API của service sở hữu.
- **Một JWT, chỉ một nơi ký.** Auth Service ký token RS256 bằng khóa riêng (tự tạo lần đầu, lưu trong bảng `signing_keys` của `auth_db`). Gateway kiểm tra bằng khóa công khai lấy ở `GET /.well-known/jwks.json`. Token mang claim `ver`; gateway hỏi Auth Service `GET /auth/session` phiên còn mở không (lưu đệm 10 giây), nên khóa tài khoản có hiệu lực sau vài giây.
- **Mật khẩu** băm bằng BCrypt; đăng nhập sai 5 lần trong 5 phút thì bị chặn một lúc (429).
- **Một dạng lỗi:** `{"status", "error", "message", "path"}`. Service không truy cập được thì gateway trả 502.
- **Lần theo một request:** gateway gán mã `X-Request-ID`, mã đi sang Auth Service và có trên từng dòng log: `docker compose logs | grep <mã>`.

---

## 3. Cài đặt và chạy

### Yêu cầu

Lệnh `install` ở mục ngay dưới tự cài những gì còn thiếu. Để biết máy cần gì:

- **Docker**: Docker Desktop trên Windows và macOS; Docker Engine có `docker compose` trên Linux. Java, Maven, Node đều chạy bên trong container. Nên dành cho Docker từ 4 GB RAM.
- **Python 3.9 trở lên** cho các lệnh cài đặt và script tài khoản demo. macOS có sẵn `python3`, Linux thường có sẵn, Windows được `scripts\install.cmd` cài.
- Không bắt buộc, để sửa code: JDK 17 (chạy Auth Service ngoài Docker), Node 24 (giao diện web có hot reload), `uv` (chạy gateway và test Python ngoài Docker).

