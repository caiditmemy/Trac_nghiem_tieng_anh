# Hướng dẫn NamBeDe

NamBeDe là hệ thống học tập cho sinh viên Trường Đại học Quy Nhơn, xây dựng theo kiến trúc **SOA (Service-Oriented Architecture)**: giảng viên tạo lớp, soạn ngân hàng câu hỏi và giao bài tập; sinh viên làm bài, luyện tập, ôn từ vựng, giữ chuỗi ngày học và thi đua trên bảng xếp hạng tuần. Hệ thống có giao diện web cho mọi vai trò và ứng dụng Android cho sinh viên.

Tài liệu này hướng dẫn cài đặt, chạy, demo và kiểm thử toàn bộ hệ thống. Danh sách API đầy đủ nằm ở [`docs/API.md`](API.md). Muốn hiểu sâu từng phần (kiến trúc, JWT, từng service, gateway, dữ liệu, web, Android, kiểm thử, triển khai) và có bài tập thực hành: [giáo trình](giao-trinh/README.md).

## Mục lục

1. [Chức năng](#1-chức-năng)
2. [Kiến trúc](#2-kiến-trúc)
3. [Cài đặt và chạy](#3-cài-đặt-và-chạy)
4. [Vai trò và quyền](#4-vai-trò-và-quyền)
5. [Kịch bản demo trên web](#5-kịch-bản-demo-trên-web)
6. [Demo kiến trúc SOA](#6-demo-kiến-trúc-soa)
7. [Ứng dụng Android](#7-ứng-dụng-android)
8. [Kiểm thử](#8-kiểm-thử)
9. [Cấu trúc thư mục](#9-cấu-trúc-thư-mục)
10. [Xử lý sự cố](#10-xử-lý-sự-cố)

---

## 1. Chức năng

| Vai trò | Làm được gì |
|---|---|
| Quản trị viên | Xem tổng quan hệ thống; tạo tài khoản giảng viên, admin; khóa, mở khóa, xóa tài khoản; chuyển sinh viên giữa gói FREE và VIP; xem, xóa mọi lớp và bài tập; xem bảng xếp hạng |
| Giảng viên | Tạo lớp và gửi mã lớp cho sinh viên; quản lý sinh viên trong lớp; soạn chủ đề và câu hỏi trắc nghiệm trong ngân hàng dùng chung, nhập câu hỏi từ Excel; giao bài tập cho lớp; xem điểm, bài làm từng sinh viên và tỉ lệ làm đúng từng câu |
| Sinh viên | Tự đăng ký; tham gia lớp bằng mã; nhận thông báo khi có bài tập mới và khi bài sắp hết hạn; làm bài tập và xem ngay điểm, đáp án, giải thích; luyện tập ngẫu nhiên hoặc theo chủ đề (FREE 20 câu, VIP 50 câu mỗi lượt); sổ từ vựng riêng; chuỗi ngày học, điểm hoạt động, bảng xếp hạng tuần; dùng cả web và Android |
| Mọi người | Đổi họ tên, đổi mật khẩu của mình; giao diện sáng / tối, dùng tốt trên điện thoại |

---

## 2. Kiến trúc

```text
          Web (React)                     Android (Kotlin)
   http://nambede.dev.localhost         http://10.0.2.2:8000
               │                                 │
               └────────────────┬────────────────┘
                                ▼
                     ┌─────────────────────┐
                     │   FastAPI Gateway   │  :8000  kiểm tra JWT, định tuyến, gộp dữ liệu (BFF), X-Request-ID
                     └──────────┬──────────┘
       ┌───────────────┬────────┴───────┬──────────────────┬────────────────────┐
       ▼               ▼                ▼                  ▼                    ▼
  Auth Service    Class Service   Exercise Service   Learning Service   Notification Service
  Spring Boot     Spring Boot     Spring Boot        FastAPI            FastAPI
    :8081           :8082           :8083              :8084              :8085
       │               │                │                  │                    │
    auth_db         class_db        exercise_db        learning_db       notification_db
       └───────────────┴────────────────┴── PostgreSQL 17 ─┴────────────────────┘

  Sự kiện qua RabbitMQ (:5672, console :15672):
    exercise.assigned  (Exercise → Notification)
    exercise.submitted (Exercise → Learning, Notification)
    user.deleted       (Auth → Class, Learning, Notification)
```

| Thành phần | Công nghệ | Cổng | Database | Phụ trách |
|---|---|---|---|---|
| Web | React 19, Vite, Tailwind CSS 4, shadcn/ui; nginx | 80 | | Giao diện cho mọi vai trò |
| Android | Kotlin, Jetpack Compose, Retrofit | | | Ứng dụng cho sinh viên |
| Gateway / BFF | FastAPI (Python 3.12) | 8000 | | Điểm vào duy nhất: kiểm tra JWT, định tuyến, gộp dữ liệu dashboard |
| Auth Service | Spring Boot 4 (Java 17) | 8081 | `auth_db` | Người dùng, đăng nhập, JWT, vai trò, trạng thái, gói FREE / VIP |
| Class Service | Spring Boot 4 | 8082 | `class_db` | Lớp học, mã lớp, sinh viên trong lớp |
| Exercise Service | Spring Boot 4 | 8083 | `exercise_db` | Bài tập, bản sao câu hỏi, bài làm, chấm điểm |
| Learning Service | FastAPI | 8084 | `learning_db` | Chủ đề, ngân hàng câu hỏi, luyện tập, từ vựng, streak, điểm, xếp hạng |
| PostgreSQL | PostgreSQL 17 | 5432 | 4 database | Một máy chủ, mỗi service một database riêng |
| Notification Service | FastAPI | 8085 | `notification_db` | Thông báo cho sinh viên: bài tập mới, bài sắp hết hạn; chỉ nhận sự kiện |
| RabbitMQ | RabbitMQ 4 | 5672, console 15672 | | Chuyển sự kiện giữa các service |

### Nguyên tắc

- **Client chỉ gọi gateway.** Web và Android gọi `/api/...`; gateway chuyển tới service phụ trách.
- **Mỗi service một database.** Không service nào đọc bảng của service khác. Cần dữ liệu thì gọi REST API của service sở hữu.
- **REST và JSON** cho lời gọi cần câu trả lời ngay, kể cả giữa Spring Boot và FastAPI. Việc chỉ cần báo cho service khác biết đi bằng **sự kiện** qua RabbitMQ.
- **Một JWT cho tất cả, chỉ một nơi ký.** Auth Service ký token RS256 bằng khóa riêng (tự tạo lần đầu, lưu trong `auth_db`). Gateway và từng service kiểm tra bằng khóa công khai lấy ở `GET /.well-known/jwks.json`. Gateway còn hỏi Auth Service phiên còn mở không (lưu đệm 10 giây), nên khóa tài khoản có hiệu lực ngay sau vài giây.
- **Một dạng lỗi:** `{"status", "error", "message", "path"}`. Service không truy cập được thì gateway trả 502.
- **Bản sao câu hỏi.** Khi giao bài (và khi bắt đầu lượt luyện tập), câu hỏi được chép sang, nên sửa ngân hàng sau đó không làm đổi bài đã giao hay điểm.

### Các luồng chính giữa service

- **Giao bài tập:** Web → Gateway → Exercise Service. Exercise Service hỏi Class Service lớp đó của ai, rồi lấy từng câu hỏi từ Learning Service (`GET /questions/{id}`) để sao chép vào `exercise_questions`.
- **Làm bài:** Exercise Service hỏi Class Service `GET /classes/{id}/students/{studentId}/exists` trước khi cho sinh viên mở bài.
- **Nộp bài và cộng điểm:** Exercise Service chấm theo bản sao, lưu điểm và ghi sự kiện `exercise.submitted` vào bảng outbox trong cùng transaction, rồi gửi lên RabbitMQ. Learning Service nhận sự kiện (đã có đủ số câu đúng, không phải hỏi lại) và cộng 20 điểm cộng thêm 1 điểm mỗi câu đúng.
- **Thông báo:** giao bài, Exercise Service phát `exercise.assigned` kèm danh sách sinh viên của lớp; Notification Service tạo thông báo "Bài tập mới" và nhắc sinh viên chưa nộp khi còn dưới 24 giờ. Nộp bài (`exercise.submitted`) thì thôi nhắc.
- **Xóa người dùng:** Auth Service phát `user.deleted`. Class Service cho sinh viên đó rời mọi lớp; Learning Service xóa lượt luyện tập, từ vựng, streak, điểm; Notification Service xóa thông báo; Exercise Service giữ bài làm cho bảng điểm.
- **Lần theo một request:** gateway gán mã `X-Request-ID`, mã đi theo mọi lời gọi giữa service và mọi sự kiện, có trên từng dòng log: `docker compose logs | grep <mã>`.
- **Luyện tập:** Learning Service hỏi Auth Service `GET /users/{id}/account-type` để biết gói FREE (20 câu) hay VIP (50 câu).
- **Họ tên:** Class Service và Learning Service lấy họ tên từ Auth Service qua `GET /users/lookup`.
- **Dashboard sinh viên:** gateway gọi song song cả 4 service rồi gộp thành một kết quả (mẫu BFF).

---

## 3. Cài đặt và chạy

### Yêu cầu

Lệnh `install` ở mục ngay dưới tự cài những gì còn thiếu. Để biết máy cần gì:

- **Docker**: Docker Desktop trên Windows và macOS; Docker Engine có `docker compose` trên Linux. Java, Maven, Node đều chạy bên trong container. Nên dành cho Docker từ 4 GB RAM.
- **Python 3.9 trở lên** cho các lệnh cài đặt và script dữ liệu demo. macOS có sẵn `python3` (cùng Command Line Tools), Linux thường có sẵn, Windows được `scripts\install.cmd` cài.
- Cho ứng dụng Android: Android SDK và một máy ảo (từ Android CLI của Google hoặc Android Studio), máy bật ảo hóa phần cứng. Có JDK 17 thì APK build ngay trên máy, nhanh hơn; không có thì build trong Docker.
- Không bắt buộc, để sửa code: Node 24 (giao diện web có hot reload), `uv` (chạy test Python ngoài Docker).

### Cài môi trường cho máy mới

```bash
git clone <địa chỉ repo> nambede
cd nambede
make install env              # macOS, Linux (hoặc: python3 scripts/deploy.py install)
scripts\install.cmd           # Windows, trong cmd hoặc PowerShell
```

`install` dò từng công cụ: cái nào đã có thì bỏ qua, còn thiếu thì cài bằng trình cài gói của hệ điều hành.

| | macOS | Windows | Linux |
|---|---|---|---|
| Trình cài gói | Homebrew (chưa có thì cài, hỏi mật khẩu máy) | winget | apt-get, dnf, pacman hoặc zypper, qua `sudo` |
| Python | có sẵn | Python 3.12 (do `install.cmd` cài) | có sẵn |
| Docker | Docker Desktop | Docker Desktop | Docker Engine và plugin compose (script chính thức `get.docker.com`), thêm bạn vào nhóm `docker` |
| JDK | OpenJDK 17 | Temurin 17 | OpenJDK 17, hoặc 21 nếu bản Linux không còn 17 |
| Android CLI | Homebrew | winget | script chính thức của Google, vào `~/.local/bin` |
| Android SDK, máy ảo | Android CLI cài platform-tools, emulator, platform 35, build-tools 35, rồi tạo máy ảo `medium_phone` nếu chưa có (tải 1–2 GB) | như macOS | như macOS, thêm bạn vào nhóm `kvm` |
| make | có sẵn cùng Command Line Tools (thiếu thì lệnh nhắc `xcode-select --install`) | không cần | gói `make` |

Cuối cùng lệnh in bảng ✓ / ✗ và những việc còn phải làm tay, ví dụ: mở Docker Desktop lần đầu để bấm đồng ý điều khoản; đăng xuất rồi đăng nhập lại để nhận nhóm `docker`, `kvm` (Linux); mở cửa sổ dòng lệnh mới (Windows); bật ảo hóa phần cứng nếu máy ảo không có tăng tốc. Thêm `--dry-run` để xem trước mà không cài gì (`make install ARGS=--dry-run`), `--no-android` để bỏ phần Android. `env` tạo `.env` từ `.env.example`, để sửa cổng hay mật khẩu admin trước lần deploy đầu (Windows: `py scripts\deploy.py env`).

Android CLI chỉ có cho macOS, Linux x86_64 và Windows x86_64. Máy Linux ARM hay Windows ARM cần Android Studio cho phần Android; phần hệ thống vẫn cài và chạy bình thường.

### Kiểm tra máy đã đủ để deploy chưa

```bash
make status                   # macOS, Linux (hoặc: python3 scripts/deploy.py status)
py scripts\deploy.py status   # Windows
```

Lệnh chỉ đọc, không thay đổi gì. Mỗi mục được đánh dấu:

| Ký hiệu | Nghĩa |
|---|---|
| ✓ | Đạt |
| ! | Cảnh báo, deploy vẫn chạy được: chưa có `.env` thì deploy tự tạo; không có JDK thì app build trong Docker; SDK còn thiếu gói nhỏ thì lần build đầu tự tải; Docker có dưới 4 GB RAM |
| ✗ | Deploy không chạy được, dòng nào cũng kèm cách sửa: chưa có Docker hoặc Docker chưa chạy, thiếu Docker Compose, cổng bị chương trình khác chiếm, chưa có Android SDK hay máy ảo, máy ảo không có tăng tốc phần cứng |

Các mục kiểm tra: Python, Docker và Docker Compose, RAM cho Docker, `.env`, các cổng 80 (`WEB_PORT`), 5432 (`POSTGRES_PORT`), 8000, 8081–8084, Android SDK, máy ảo và tăng tốc phần cứng, JDK. Sau dòng kết luận, lệnh in tình trạng từng container, gateway, số liệu (tài khoản, lớp, câu hỏi, bài tập, top xếp hạng tuần), máy ảo và app. Chưa đủ thì trả mã lỗi 1, nên `make status && make deploy` chỉ deploy khi đủ. `--no-android` để không xét phần Android.

### Dựng hệ thống bằng một lệnh

```bash
make deploy                   # macOS, Linux (hoặc: python3 scripts/deploy.py)
py scripts\deploy.py          # Windows
```

Lệnh deploy làm lần lượt:

1. Kiểm tra môi trường như `make status`: còn mục ✗ thì dừng, chưa làm gì.
2. Tạo `.env` từ `.env.example` nếu chưa có.
3. `docker compose up -d --build --wait`: build và chạy PostgreSQL, 4 service, gateway, web, chờ tất cả healthy (lần đầu mất vài phút).
4. Tạo dữ liệu demo (bảng ở mục dưới).
5. Build APK, mở máy ảo, cài và mở app. Máy không cần phần Android thì thêm `--no-android`.
6. In địa chỉ web, Swagger và tài khoản đăng nhập.

Chạy lại bao nhiêu lần cũng được: image đã build thì dùng lại, dữ liệu đã có thì giữ nguyên. Tùy chọn: `--no-android`, `--no-seed`, `--avd <tên máy ảo>`, `--build docker` (luôn build APK trong Docker). Với `make` thì truyền qua `ARGS`, ví dụ `make deploy ARGS="--no-android"`. Từng phần riêng:

| macOS, Linux | Windows | Làm gì |
|---|---|---|
| `make status` | `py scripts\deploy.py status` | Máy đã đủ để deploy chưa, hệ thống đang chạy ra sao |
| `make install` | `scripts\install.cmd` | Cài các công cụ máy còn thiếu (mục trên) |
| `make env` | `py scripts\deploy.py env` | Tạo `.env` nếu chưa có |
| `make deploy` | `py scripts\deploy.py` | Toàn bộ các bước trên |
| `make backend` | `py scripts\deploy.py backend` | Chỉ hệ thống trong Docker |
| `make seed` | `py scripts\deploy.py seed` | Chỉ dữ liệu demo |
| `make android` | `py scripts\deploy.py android` | Chỉ app Android: build, mở máy ảo, cài, mở app |
| `make smoke` | `py scripts\deploy.py smoke` | Tự kiểm tra app trên máy ảo (mục 7) |
| `make stop` | `py scripts\deploy.py stop` | Dừng các container, giữ dữ liệu |

### Làm tay từng bước

```bash
cp .env.example .env          # không có bí mật nào phải điền: Auth Service tự tạo khóa ký token
docker compose up -d --build  # lần đầu mất vài phút để tải thư viện và build
docker compose ps             # chờ tất cả các dòng "healthy"
```

| Địa chỉ | Dùng để |
|---|---|
| http://nambede.dev.localhost | Trang web (domain `*.localhost` tự trỏ về máy mình, không cần sửa `/etc/hosts`) |
| http://localhost:8000/docs | Swagger chung: menu chọn gateway hoặc từng service, gọi thử qua gateway (cách dùng: [giáo trình, bài 2](giao-trinh/02-swagger-va-curl.md)) |
| http://localhost:8081/swagger-ui.html … 8083, http://localhost:8084/docs | Swagger riêng của từng service, gọi thẳng service (để học, không qua gateway) |
| http://localhost:8085/docs | Swagger riêng của Notification Service |
| http://localhost:15672 | Console của RabbitMQ (`nambede` / `nambede`): các queue, số sự kiện đang chờ, queue `nambede.dead-letter` |

Tài khoản quản trị viên tạo sẵn: `admin@nambede.local` / `Admin@123` (đổi bằng `ADMIN_EMAIL`, `ADMIN_PASSWORD` trong `.env` **trước** lần chạy đầu tiên).

### Dữ liệu demo có sẵn

Lệnh deploy đã tạo sẵn dữ liệu demo. Chạy riêng bước này sau khi hệ thống healthy: `make seed`, `py scripts\deploy.py seed` (Windows), hoặc gọi thẳng `python3 scripts/demo_data.py`.

Script chỉ dùng thư viện chuẩn của Python và gọi qua gateway như một client, nên dữ liệu đi qua đúng các quy tắc của từng service (câu hỏi được nhập bằng API nhập CSV, điểm do Learning Service tính). Trên hệ thống trống, script tạo:

| Dữ liệu | Chi tiết |
|---|---|
| Giảng viên | `teacher1@nambede.local` (Trần Thị B), `teacher2@nambede.local` (Lê Văn C), mật khẩu `Teacher@123` |
| Sinh viên | `student1@nambede.local` … `student4@nambede.local`, mật khẩu `Student@123`; `student2` là VIP |
| Lớp | Tiếng Anh 10A1 (student1, 2, 3), Lập trình Web - 46K1 (student4), Toán 11B2 - HK1 của teacher2 (student2) |
| Câu hỏi | 15 câu trong 3 chủ đề: Thì hiện tại đơn, Thì quá khứ đơn, Từ vựng trường học |
| Bài tập | 2 bài của lớp Tiếng Anh 10A1: student1 và student2 đã nộp, student3 đang làm dở |
| Luyện tập, từ vựng | 3 lượt luyện tập (student1, 2, 3); 4 từ trong sổ của student1 và student2 |
| Xếp hạng tuần | Phạm Thị D 75 điểm, Nguyễn Văn A 38 điểm, Hoàng Văn E 12 điểm |

Cuối cùng script in danh sách tài khoản. Chạy lại không tạo trùng: tài khoản, lớp, câu hỏi, bài tập, bài làm đã có thì giữ nguyên. Gọi thẳng `demo_data.py` thì có thêm tùy chọn: gateway ở địa chỉ khác thì `--api http://<máy>:8000/api`; tài khoản admin đọc từ `.env`, hoặc truyền `--admin-email`, `--admin-password`.

### Dừng, chạy lại, xóa dữ liệu

| Việc | Lệnh |
|---|---|
| Dừng, giữ dữ liệu | `docker compose stop` |
| Chạy lại | `docker compose up -d` |
| Build lại một service sau khi sửa code | `docker compose up -d --build learning-service` |
| Xem log | `docker compose logs -f gateway` |
| Xóa toàn bộ dữ liệu, tạo lại 4 database trống | `docker compose down -v` rồi `docker compose up -d` |

---

## 4. Vai trò và quyền

| | Quản trị viên | Giảng viên | Sinh viên |
|---|---|---|---|
| Tạo tài khoản | Mọi vai trò | | Tự đăng ký (luôn là sinh viên) |
| Lớp học | Xem, sửa, xóa mọi lớp | Tạo; sửa, xóa lớp của mình; xóa sinh viên khỏi lớp | Tham gia bằng mã, rời lớp |
| Ngân hàng câu hỏi | Sửa, xóa mọi câu | Xem tất cả; sửa, xóa câu mình soạn; nhập từ Excel | Không xem được (tránh lộ đáp án) |
| Bài tập | Xem kết quả, xóa mọi bài | Giao cho lớp mình dạy; xem kết quả, xóa bài mình giao | Làm và nộp bài của lớp mình |
| Luyện tập, từ vựng, streak | | | Có |
| Bảng xếp hạng tuần | Xem | Xem | Xem, có thêm hạng và điểm của mình |

Menu trên web: admin dùng thanh bên trái; giảng viên và sinh viên dùng thanh trên cùng (trên màn hình vừa chỉ còn icon, trên điện thoại là một hàng cuộn ngang).

---

## 5. Kịch bản demo trên web

Kịch bản dưới đây đi từ một hệ thống trống. Tên người và lớp chỉ là ví dụ. Nếu đã chạy script dữ liệu demo (mục 3) thì tài khoản, lớp, bài tập đã có sẵn: bỏ qua các bước tạo, đăng nhập bằng tài khoản trong bảng ở mục 3 để xem từng vai trò.

![Trang đăng nhập](images/web-dang-nhap.jpg)

### 5.1 Quản trị viên

1. Đăng nhập `admin@nambede.local` / `Admin@123`. Trang Tổng quan cho biết số người dùng, giảng viên, sinh viên, lớp học.
2. Vào **Người dùng**, bấm **Tạo tài khoản**: tạo giảng viên, ví dụ `teacher1@nambede.local` / `Teacher@123`, vai trò Giảng viên.
3. Ở cùng trang, menu ba chấm của từng người có: **Nâng lên VIP** / **Chuyển về FREE**, khóa / mở khóa, xóa tài khoản. Đổi vai trò làm qua API (`PUT /users/{id}/role`, xem `docs/API.md`).

![Tổng quan của quản trị viên](images/web-admin-tong-quan.png)

![Quản lý người dùng](images/web-admin-nguoi-dung.png)

### 5.2 Giảng viên

1. Đăng nhập tài khoản giảng viên vừa tạo. Nên đổi mật khẩu ở menu tài khoản → **Tài khoản của tôi**.
2. **Lớp học → Tạo lớp**, ví dụ "Tiếng Anh 10A1". Hệ thống sinh mã lớp 6 ký tự; bấm nút chép mã để gửi cho sinh viên.
3. **Ngân hàng câu hỏi → Thêm chủ đề** (ví dụ "Thì hiện tại đơn"), rồi **Thêm câu hỏi**: nội dung, 4 đáp án, chọn đáp án đúng, giải thích.
4. Nhiều câu một lúc: **Nhập từ Excel → Tải file mẫu**, điền câu hỏi (mỗi dòng một câu), chọn chủ đề và file, bấm **Xem trước**. Dòng lỗi được ghi rõ lý do (thiếu đáp án, đáp án đúng không phải A đến D, trùng câu đã có); bấm **Nhập N câu** để lưu các dòng hợp lệ.
5. **Bài tập → Giao bài tập** (hoặc nút **Giao bài tập** trong trang chi tiết lớp): chọn lớp, hạn nộp, tiêu đề, tích các câu hỏi theo thứ tự muốn đưa vào bài, bấm **Giao bài**.
6. Sau khi sinh viên nộp, mở bài tập để xem: số bài đã nộp, điểm trung bình, điểm và bài làm của từng sinh viên, tỉ lệ làm đúng từng câu.

![Chi tiết lớp](images/web-gv-chi-tiet-lop.png)

![Ngân hàng câu hỏi](images/web-gv-ngan-hang-cau-hoi.png)

![Giao bài tập](images/web-gv-giao-bai.png)

![Kết quả bài tập](images/web-gv-ket-qua-bai-tap.png)

### 5.3 Sinh viên

1. Ở trang đăng nhập bấm **Đăng ký** để tạo tài khoản sinh viên, ví dụ `student1@nambede.local` / `Student@123`.
2. **Lớp học → Tham gia lớp**, nhập mã lớp giảng viên gửi.
3. **Tổng quan** hiện số lớp, bài tập chưa làm, chuỗi ngày học, điểm hoạt động và hạng tuần. Cả bốn con số đến từ một lần gọi `/api/dashboard/student`.
4. **Chuông thông báo** trên thanh trên cùng: số thông báo chưa đọc; "Bài tập mới" khi giảng viên giao bài cho lớp mình, "Sắp hết hạn" khi bài còn dưới 24 giờ mà chưa nộp. Bấm vào một thông báo để mở bài tập.
5. **Bài tập → Làm bài**: chọn đáp án (lưu ngay khi chọn, thoát ra vẫn còn), bấm **Nộp bài**. Nộp xong thấy ngay điểm thang 10, đáp án đúng và giải thích. Mỗi bài nộp một lần; quá hạn thì không làm được nữa.
6. **Luyện tập**: chọn Ngẫu nhiên hoặc Theo chủ đề và số câu. Tài khoản FREE bị khóa lựa chọn 30 và 50 câu; khi admin nâng lên VIP thì chọn được 50 câu ngay, không cần đăng nhập lại. Nộp xong thấy điểm, giải thích, điểm hoạt động nhận được và chuỗi ngày học.
7. **Từ vựng**: lưu từ mới kèm nghĩa và ví dụ; bấm **Che nghĩa** để tự kiểm tra.
8. **Xếp hạng**: top 10 tuần này, hạng và điểm của mình, các lần nhận điểm gần đây (cả điểm từ bài tập, đến qua sự kiện `exercise.submitted`).

| Hoạt động | Điểm hoạt động |
|---|---|
| Nộp bài tập giảng viên giao | +20 |
| Nộp lượt luyện tập | +10 |
| Mỗi câu trả lời đúng | +1 |

Ngày nào sinh viên nộp lượt luyện tập, nộp bài tập hoặc lưu từ mới thì ngày đó được tính vào chuỗi ngày học (theo giờ Việt Nam). Bảng xếp hạng tính từ thứ Hai đến Chủ nhật.

![Tổng quan của sinh viên](images/web-sv-tong-quan.png)

![Kết quả bài tập của sinh viên](images/web-sv-ket-qua-bai-tap.png)

![Luyện tập](images/web-sv-luyen-tap.png)

![Sổ từ vựng](images/web-sv-tu-vung.png)

![Bảng xếp hạng tuần](images/web-sv-xep-hang.png)

### 5.4 Demo bản sao câu hỏi

Điểm này cho thấy Exercise Service giữ dữ liệu của mình thay vì đọc ngân hàng của Learning Service:

1. Giảng viên giao một bài có câu "She ___ to school every day." (đáp án đúng B).
2. Sinh viên làm bài, chọn B, chưa nộp.
3. Giảng viên vào Ngân hàng câu hỏi, sửa câu đó: đổi đáp án đúng sang A.
4. Sinh viên nộp bài: câu đó vẫn được tính **đúng**, vì bài chấm theo bản sao lúc giao. Trang kết quả của giảng viên cũng vẫn hiện đáp án B.

---

## 6. Demo kiến trúc SOA

Các lệnh sau chạy ở thư mục gốc của repo, khi hệ thống đang chạy.

**Gateway trả 502 khi một service tắt, các service khác vẫn chạy:**

```bash
docker compose stop class-service
curl -s http://nambede.dev.localhost/api/classes -H "Authorization: Bearer $TOKEN"
# {"status":502,"error":"Bad Gateway","message":"class-service is unavailable","path":"/api/classes"}
docker compose start class-service
```

Trong lúc Class Service tắt, trên web của sinh viên:

- Trang **Lớp học** báo "Dịch vụ tạm thời không khả dụng".
- Trang **Bài tập** cũng báo lỗi: Exercise Service cần hỏi Class Service sinh viên học lớp nào.
- **Luyện tập**, **Từ vựng**, **Xếp hạng** vẫn dùng bình thường vì chỉ cần Learning Service.
- **Tổng quan** vẫn mở được; ô Lớp học và Bài tập chưa làm hiện "—", chuỗi ngày học và điểm vẫn có số.

**Dashboard (BFF) vẫn trả về khi thiếu một service:** tắt `learning-service` rồi mở Tổng quan của sinh viên: ô Chuỗi ngày học và Điểm hoạt động hiện "—" (giá trị `null`), các ô khác vẫn có số.

**Nộp bài khi Learning Service hoặc RabbitMQ tắt:** bài vẫn nộp và chấm điểm bình thường. Sự kiện `exercise.submitted` nằm chờ (trong queue khi Learning Service tắt, trong bảng `outbox_events` khi RabbitMQ tắt); bật lại thì vài giây sau điểm hoạt động được cộng, và chỉ cộng một lần.

**Notification Service tắt:** chuông vẫn hiện nhưng không có số; giảng viên vẫn giao bài bình thường. Sự kiện `exercise.assigned` nằm chờ trong queue `notification-service.events`, bật lại thì sinh viên nhận thông báo.

**Lần theo một request qua mọi service:** gửi kèm một mã, rồi tìm mã đó trong log của cả hệ thống:

```bash
curl -s -o /dev/null -H "X-Request-ID: demo-1" -H "Authorization: Bearer $TOKEN" http://localhost:8000/api/classes
docker compose logs | grep demo-1   # gateway, Class Service, rồi Auth Service (Class hỏi họ tên): mỗi lời gọi một dòng
```

**Khóa tài khoản có hiệu lực ngay, không chờ token hết hạn:** đăng nhập `student4` trên web. Ở cửa sổ khác, admin khóa `student4` (trang Người dùng). Trong vòng 10 giây, thao tác kế tiếp của `student4` bị đưa về trang đăng nhập: gateway hỏi Auth Service `GET /auth/session` và nhận 401 `"Account is locked"`.

**Auth Service tắt khi đang luyện tập:** Learning Service không hỏi được gói tài khoản nên tạm tính FREE (tối đa 20 câu), trang Luyện tập ghi rõ "chưa kiểm tra được gói tài khoản".

**Gọi thẳng service không qua gateway vẫn phải có token:**

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8082/classes   # 401
```

---

## 7. Ứng dụng Android

Ứng dụng dành cho sinh viên, gọi cùng gateway và cùng JWT như web. Chi tiết kỹ thuật ở [`android/readme.md`](../android/readme.md).

Thanh dưới có 5 tab: **Tổng quan**, **Bài tập**, **Luyện tập**, **Từ vựng**, **Xếp hạng**. Biểu tượng ở góc phải thanh trên cùng mở màn **Tài khoản**: đổi họ tên, đổi mật khẩu, đăng xuất. Sổ từ vựng dùng chung với web: từ thêm trên điện thoại hiện ngay trên web và ngược lại.

- **Một lệnh:** `make android` (Windows: `py scripts\deploy.py android`) build APK, mở máy ảo, cài và mở app; `make deploy` đã gồm bước này. Có Android CLI thì script dùng nó để mở máy ảo, cài app và đọc màn hình; không có thì dùng `emulator` và `adb` của SDK. Ứng dụng gọi `http://10.0.2.2:8000/api/` (địa chỉ của máy tính khi nhìn từ máy ảo).
- **Android Studio:** mở thư mục `android/`, bấm Run.
- **Tự kiểm tra trên máy ảo:** `make smoke` (Windows: `py scripts\deploy.py smoke`) xóa dữ liệu app, đăng nhập bằng `student1@nambede.local`, mở Tổng quan, 4 tab còn lại và màn Tài khoản, kiểm tra tiêu đề từng màn và chụp ảnh vào `android/app/build/smoke/`. Bước nào sai thì dừng và lưu ảnh lúc lỗi.
- **Điện thoại thật** cùng Wi-Fi: build với IP của máy tính, ví dụ `./gradlew installDebug -PnambedeApiUrl=http://192.168.1.10:8000/api/`.
- **Bản release:** `assembleRelease` bật R8 bỏ mã và tài nguyên không dùng, APK khoảng 1,7 MB thay vì 11 MB. CI trên GitLab build sẵn cả bản debug và bản release để tải về (mục 8).
- Đăng nhập bằng tài khoản sinh viên (tạo trên web hoặc bằng script dữ liệu demo). Tài khoản giảng viên, admin sẽ được nhắc dùng trang web.

Màn hình (ảnh tạo bằng Paparazzi từ chính mã nguồn, dữ liệu mẫu):

| Đăng nhập | Tổng quan | Bài tập |
|---|---|---|
| <img src="../android/app/src/test/snapshots/images/vn.edu.qnu.st.nambede.ui_ScreenshotTest_login_login.png" width="230" alt="Đăng nhập"> | <img src="../android/app/src/test/snapshots/images/vn.edu.qnu.st.nambede.ui_ScreenshotTest_home_home.png" width="230" alt="Tổng quan"> | <img src="../android/app/src/test/snapshots/images/vn.edu.qnu.st.nambede.ui_ScreenshotTest_exercises_exercises.png" width="230" alt="Danh sách bài tập"> |
| **Làm bài** | **Kết quả bài tập** | **Luyện tập** |
| <img src="../android/app/src/test/snapshots/images/vn.edu.qnu.st.nambede.ui_ScreenshotTest_takeExercise_take-exercise.png" width="230" alt="Làm bài"> | <img src="../android/app/src/test/snapshots/images/vn.edu.qnu.st.nambede.ui_ScreenshotTest_exerciseResult_exercise-result.png" width="230" alt="Kết quả bài tập"> | <img src="../android/app/src/test/snapshots/images/vn.edu.qnu.st.nambede.ui_ScreenshotTest_practice_practice.png" width="230" alt="Luyện tập"> |
| **Kết quả luyện tập** | **Từ vựng** | **Xếp hạng tuần** |
| <img src="../android/app/src/test/snapshots/images/vn.edu.qnu.st.nambede.ui_ScreenshotTest_practiceResult_practice-result.png" width="230" alt="Kết quả luyện tập"> | <img src="../android/app/src/test/snapshots/images/vn.edu.qnu.st.nambede.ui_ScreenshotTest_vocabulary_vocabulary.png" width="230" alt="Sổ từ vựng"> | <img src="../android/app/src/test/snapshots/images/vn.edu.qnu.st.nambede.ui_ScreenshotTest_ranking_ranking.png" width="230" alt="Xếp hạng tuần"> |
| **Tài khoản** | **Chế độ tối** | |
| <img src="../android/app/src/test/snapshots/images/vn.edu.qnu.st.nambede.ui_ScreenshotTest_profile_profile.png" width="230" alt="Tài khoản"> | <img src="../android/app/src/test/snapshots/images/vn.edu.qnu.st.nambede.ui_ScreenshotTest_homeDark_home-dark.png" width="230" alt="Tổng quan, chế độ tối"> | |

---

## 8. Kiểm thử

Không cần cài Java hay Android Studio: các lệnh Java và Android chạy trong container.

| Thành phần | Lệnh (chạy trong thư mục của thành phần) | Kiểm tra gì |
|---|---|---|
| Auth Service | `docker run --rm -v "$PWD":/workspace -v nambede-m2:/root/.m2 -w /workspace eclipse-temurin:17-jdk-noble ./mvnw -B -ntp verify` | JWT RS256, JWK Set, chặn token giả (khóa lạ, nhầm thuật toán); phiên đăng nhập (`token_version`); quyền theo vai trò; tự đổi họ tên, mật khẩu; chặn đăng nhập sai nhiều lần |
| Class Service | lệnh như trên | Mã lớp, tham gia, rời lớp, quyền giảng viên |
| Exercise Service | lệnh như trên | Sao chép câu hỏi, làm một lần, hạn nộp, chấm thang 10, ghi sự kiện vào outbox và gửi lên RabbitMQ |
| Gateway | `uv run pytest` | Định tuyến, 401, 502, dashboard gộp 4 service và trường hợp service tắt, Swagger chung |
| Learning Service | `uv run pytest` | Ngân hàng câu hỏi, nhập Excel / CSV, giới hạn FREE / VIP, chấm luyện tập, streak qua nhiều ngày, xếp hạng tuần, sổ từ vựng |
| Web | `npm test && npm run build && npm run lint` | Thông báo lỗi, gắn token, chặn route theo vai trò; kiểu TypeScript, build, lint |
| Notification Service | `uv run pytest` | Thông báo bài mới, nhận trùng sự kiện, đánh dấu đã đọc, nhắc hạn nộp đúng lúc và một lần, xóa người dùng, `X-Request-ID` |
| Toàn hệ thống | `python3 scripts/system_test.py` ở thư mục gốc, khi hệ thống đang chạy (khoảng 1 phút) | Qua gateway như một client: thông báo bài mới; nộp bài thì có điểm qua RabbitMQ; nhắc hạn nộp; xóa sinh viên thì các service dọn dữ liệu; `X-Request-ID` |
| App Android trên máy ảo | `make smoke` ở thư mục gốc (Windows: `py scripts\deploy.py smoke`) | Đăng nhập qua gateway thật, Tổng quan, 4 tab, màn Tài khoản; ảnh chụp từng màn |
| Android | xem [`android/readme.md`](../android/readme.md) | JSON của gateway, client, định dạng; đổi mật khẩu sai không bị đăng xuất; test gọi gateway thật; ảnh màn hình Paparazzi |

Kiểm tra nhanh toàn hệ thống bằng curl: làm theo các khối lệnh trong `README.md` ở thư mục gốc (mục "Kiểm tra nhanh bằng curl"), mỗi khối ứng với một phase, từ đăng nhập đến luyện tập và nhập câu hỏi từ Excel.

### CI trên GitLab

`.gitlab-ci.yml` chạy các lệnh test ở bảng trên mỗi khi push, trong đúng các image mà Dockerfile dùng. Mỗi thành phần là một job và chỉ chạy khi thư mục của nó thay đổi:

| Job | Làm gì |
|---|---|
| `auth-service`, `class-service`, `exercise-service` | `./mvnw verify`: biên dịch, unit test, đóng gói jar |
| `gateway`, `learning-service`, `notification-service` | `uv run --locked pytest` với đúng phiên bản thư viện trong `uv.lock` |
| `web` | `npm ci`, lint, unit test, kiểm tra kiểu và build |
| `android` | Unit test, so ảnh màn hình với ảnh đã lưu, build APK debug và release; tải hai APK ở mục Artifacts của job (giữ 1 tuần) |
| `system-test` | Dựng cả hệ thống bằng Docker-in-Docker (`docker compose up --wait`) rồi chạy `scripts/system_test.py`; log của mọi container ở Artifacts. Cần runner cho phép `privileged` |

Kết quả test hiện trong tab Tests của pipeline. GitLab cần một runner dùng Docker. Chạy thử một job trên máy mình (cần Docker): `npx gitlab-ci-local gateway`.

---

## 9. Cấu trúc thư mục

```text
nambede/
├── docker-compose.yml          # chạy toàn bộ: postgres, rabbitmq, 5 service, gateway, web
├── Makefile                    # lối tắt cho scripts/deploy.py trên macOS, Linux
├── .env.example                # cấu hình mẫu: tài khoản admin, RabbitMQ, cổng
├── infra/postgres/init/        # tạo 5 database khi Postgres chạy lần đầu
├── services/
│   ├── gateway/                # FastAPI: định tuyến, JWT, dashboard BFF
│   ├── auth-service/           # Spring Boot: người dùng, đăng nhập, JWT
│   ├── class-service/          # Spring Boot: lớp học
│   ├── exercise-service/       # Spring Boot: bài tập, bài làm, chấm điểm
│   ├── learning-service/       # FastAPI: câu hỏi, luyện tập, từ vựng, streak, xếp hạng
│   └── notification-service/   # FastAPI: thông báo cho sinh viên, chỉ nhận sự kiện
├── web/                        # React: giao diện web, nginx khi chạy trong Docker
├── android/                    # Kotlin, Jetpack Compose: ứng dụng cho sinh viên
├── scripts/deploy.py           # cài đặt bằng một lệnh: Docker, dữ liệu demo, app Android
├── scripts/demo_data.py        # tạo dữ liệu demo qua gateway
├── scripts/system_test.py      # kiểm thử toàn hệ thống qua gateway, cả sự kiện qua RabbitMQ
├── .gitlab-ci.yml              # CI: test từng thành phần trên GitLab
└── docs/                       # tài liệu này, API.md, ảnh màn hình, giao-trinh/ (giáo trình)
```

Mỗi service có `README.md` riêng mô tả API và cách chạy test của service đó.

---

## 10. Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Bị đăng xuất ngay sau khi admin khóa hay đổi vai trò tài khoản | Đúng thiết kế: token cũ hết dùng được trong vòng 10 giây. Mở khóa rồi đăng nhập lại |
| Mọi API báo 502 `auth-service is unavailable` ngay sau khi khởi động | Service chưa lấy được khóa công khai của Auth Service: chờ Auth Service healthy (`docker compose ps`) rồi thử lại |
| Windows báo không có lệnh `py` | Chạy `scripts\install.cmd` (tự cài Python), hoặc cài từ python.org; rồi mở lại cửa sổ dòng lệnh |
| Linux: `docker` báo permission denied sau khi cài | Đăng xuất rồi đăng nhập lại để nhận nhóm `docker` (hoặc chạy `newgrp docker`) |
| Windows: Docker Desktop báo cần WSL 2 | Mở PowerShell bằng quyền Admin, chạy `wsl --install`, khởi động lại máy rồi mở Docker Desktop |
| Không có lệnh `make` | Windows: dùng `py scripts\deploy.py`; Linux: cài gói `make`, hoặc `python3 scripts/deploy.py` |
| Deploy dừng ở bước kiểm tra môi trường | Làm theo gợi ý ở các dòng ✗; thiếu công cụ thì `make install` (Windows: `scripts\install.cmd`); không cần app Android thì thêm `--no-android`; SDK ở chỗ lạ thì đặt `ANDROID_HOME` |
| Không biết hệ thống đang chạy tới đâu | `make status`: từng container, gateway, số liệu, máy ảo và app |
| Máy ảo không mở được | Bật ảo hóa (VT-x / AMD-V) trong BIOS; Windows bật Windows Hypervisor Platform; Linux thêm user vào nhóm `kvm` |
| Cổng 80 đã bị dùng | Đặt `WEB_PORT=8080` trong `.env`, mở http://nambede.dev.localhost:8080 |
| Cổng 5432 đã bị dùng (PostgreSQL cài sẵn trên máy) | Đổi `POSTGRES_PORT` trong `.env` hoặc tắt PostgreSQL trên máy |
| Trình duyệt không mở được `nambede.dev.localhost` | Dùng http://localhost (cùng trang web) |
| Một service không "healthy" | `docker compose logs <tên service>`; các service Spring Boot cần khoảng 1 phút để khởi động lần đầu |
| Một lỗi xảy ra mà không biết ở service nào | Lấy header `X-Request-ID` của câu trả lời (DevTools, tab Network), rồi `docker compose logs \| grep <mã>` |
| Điểm hoạt động hay thông báo không tới | Mở http://localhost:15672, tab Queues: message đang chờ ở queue nào, queue đó có consumer không; sự kiện lỗi nằm ở `nambede.dead-letter` |
| Web báo "Dịch vụ tạm thời không khả dụng" | Service phía sau đang tắt hoặc đang khởi động: `docker compose ps`, rồi `docker compose start <tên service>` |
| Đăng nhập báo tài khoản bị khóa | Admin mở khóa ở trang Người dùng |
| Quên mật khẩu admin | `docker compose down -v` để làm lại từ đầu (mất toàn bộ dữ liệu), admin được tạo lại từ `.env` |
| Android: "Không kết nối được máy chủ" | Kiểm tra gateway đang chạy (`curl http://localhost:8000/api/health`); máy ảo dùng `10.0.2.2`; điện thoại thật cần IP của máy tính và tường lửa cho phép cổng 8000 |
| Script dữ liệu demo báo "Không gọi được gateway" | Hệ thống chưa chạy hoặc chưa khởi động xong: chờ `docker compose ps` báo healthy; gateway ở cổng khác thì thêm `--api` |
| Muốn dữ liệu sạch để demo lại | `docker compose down -v && docker compose up -d`, chờ healthy, rồi `python3 scripts/demo_data.py` hoặc làm lại mục 5 |
