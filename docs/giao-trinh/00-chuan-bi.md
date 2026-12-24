# Bài 0. Chuẩn bị và chạy hệ thống

## Mục tiêu

- Cài đủ công cụ cho máy (Windows, macOS hoặc Linux) bằng một lệnh.
- Biết máy đã đủ để chạy hệ thống chưa, đọc được kết quả kiểm tra.
- Dựng toàn bộ hệ thống, nạp dữ liệu demo, mở web và app Android.
- Dạo một vòng hệ thống với ba vai trò: quản trị viên, giảng viên, sinh viên.

## 1. Lấy mã nguồn

```bash
git clone <địa chỉ repo> nambede
cd nambede
```

Mọi lệnh trong giáo trình chạy ở thư mục gốc `nambede/`, trừ khi ghi khác.

## 2. Ba lệnh cho một máy mới

| Bước | macOS, Linux | Windows |
|---|---|---|
| 1. Cài môi trường (một lần) | `make install env` | `scripts\install.cmd` |
| 2. Kiểm tra đủ để chạy chưa | `make status` | `py scripts\deploy.py status` |
| 3. Dựng hệ thống | `make deploy` | `py scripts\deploy.py` |

Cả ba lệnh đều gọi một script Python duy nhất, [`scripts/deploy.py`](../../scripts/deploy.py); `Makefile` chỉ là lối tắt. Máy không có `make` thì gõ thẳng `python3 scripts/deploy.py install`, `python3 scripts/deploy.py status`, `python3 scripts/deploy.py`.

### Bước 1: `install`

Lệnh dò từng công cụ, cái nào có rồi thì bỏ qua, còn thiếu thì cài bằng trình cài gói của hệ điều hành (Homebrew, winget, apt, dnf, pacman, zypper):

- **Docker**: chạy database, các service và web trong container, nên máy không cần cài Java, Maven hay Node.
- **JDK 17**: build app Android ngay trên máy (nhanh). Thiếu thì app được build trong Docker.
- **Android CLI** của Google, các gói Android SDK và một máy ảo Android.

Cuối cùng lệnh in bảng ✓ / ✗ và những việc còn phải làm tay, ví dụ mở Docker Desktop lần đầu để đồng ý điều khoản. `env` tạo file `.env` với khóa ký JWT ngẫu nhiên. Muốn xem trước sẽ cài gì: `make install ARGS=--dry-run`.

### Bước 2: `status`

```text
==> Môi trường: đủ để deploy chưa?
    ✓ Python 3.9.6
    ✓ Docker 29.8.1 đang chạy
    ✓ Docker Compose 5.5.1
    ✓ Đã có .env
    ✓ Các cổng 80, 5432, 8000, 8081, 8082, 8083, 8084, 8085, 5672, 15672: còn trống hoặc NamBeDe đang dùng
    ✓ Android SDK: /Users/.../Android/Sdk
    ✓ Máy ảo: Pixel_API_34
    ✓ JDK để build app: ...

    => Đủ để deploy: make deploy
```

- **✓** đạt; **!** cảnh báo nhưng vẫn chạy được; **✗** chưa chạy được, dòng nào cũng kèm cách sửa.
- Sau phần kết luận là tình trạng từng container, số liệu trong hệ thống, máy ảo và app.
- Máy chưa đủ thì lệnh trả mã lỗi 1, nên `make status && make deploy` chỉ deploy khi đủ.

### Bước 3: `deploy`

`deploy` tự kiểm tra như `status` trước; còn mục ✗ thì dừng và chưa làm gì cả. Đủ rồi thì lần lượt:

1. Tạo `.env` nếu chưa có.
2. `docker compose up -d --build --wait`: build và chạy PostgreSQL, RabbitMQ, 5 service, gateway, web, chờ tất cả healthy. Lần đầu mất vài phút để tải thư viện.
3. Nạp dữ liệu demo bằng [`scripts/demo_data.py`](../../scripts/demo_data.py).
4. Build app Android, mở máy ảo, cài và mở app.
5. In địa chỉ và tài khoản đăng nhập.

Không cần phần Android thì `make deploy ARGS=--no-android`. Chạy lại `deploy` bao nhiêu lần cũng được: image đã build thì dùng lại, dữ liệu đã có thì giữ nguyên.

## 3. Địa chỉ và tài khoản

| Địa chỉ | Dùng để |
|---|---|
| http://nambede.dev.localhost | Trang web (`*.localhost` tự trỏ về máy mình; không mở được thì dùng http://localhost) |
| http://localhost:8000/docs | Swagger chung của toàn hệ thống (bài 2) |
| http://localhost:8000/api/... | API Gateway, cửa vào duy nhất của web và app |

Dữ liệu demo tạo sẵn các tài khoản:

| Vai trò | Email | Mật khẩu |
|---|---|---|
| Quản trị viên | `admin@nambede.local` | `Admin@123` |
| Giảng viên | `teacher1@nambede.local`, `teacher2@nambede.local` | `Teacher@123` |
| Sinh viên | `student1@nambede.local` … `student4@nambede.local` (`student2` là VIP) | `Student@123` |

## 4. Dạo một vòng

Làm theo [mục 5 của hướng dẫn](../HUONG-DAN.md#5-kịch-bản-demo-trên-web) để đi qua từng vai trò. Tối thiểu nên thử:

1. Đăng nhập `teacher1`: xem lớp **Tiếng Anh 10A1**, ngân hàng câu hỏi, kết quả **Bài 1**.
2. Đăng nhập `student1` trên web: làm **Bài 2**, rồi xem **Xếp hạng** thay đổi.
3. Trên máy ảo, app đã đăng nhập sẵn hoặc đăng nhập `student1`: điểm và bài vừa làm hiện ngay, vì web và app dùng chung dữ liệu qua cùng gateway.
4. `make smoke`: script tự đăng nhập app, mở từng màn và chụp ảnh vào `android/app/build/smoke/`.

## 5. Dừng, chạy lại, làm sạch

| Việc | Lệnh |
|---|---|
| Dừng, giữ dữ liệu | `make stop` |
| Chạy lại | `make deploy` |
| Xem log | `make logs`, hoặc `docker compose logs -f gateway` cho một service |
| Xóa toàn bộ dữ liệu | `docker compose down -v`, rồi `make deploy` để có lại dữ liệu demo |

## Thực hành

1. Chạy `make status`, chép kết quả vào vở. Mục nào là **!**, vì sao vẫn chạy được?
2. Dừng riêng một service: `docker compose stop class-service`. Chạy lại `make status`, xem dòng nào đổi. Mở web bằng tài khoản sinh viên: trang nào còn dùng được, trang nào báo lỗi? Bật lại: `docker compose start class-service`.
3. Đổi `WEB_PORT=8080` trong `.env`, chạy `make deploy`, mở http://nambede.dev.localhost:8080. Đổi lại như cũ.

## Câu hỏi ôn tập

1. Vì sao máy học viên không cần cài Java, Maven hay Node để chạy hệ thống?
2. `make status` khác `make deploy` ở điểm nào? Vì sao `deploy` kiểm tra trước rồi mới làm?
3. Ở thực hành 2, vì sao tắt Class Service mà một số trang vẫn chạy? (Bài 8 trả lời chi tiết.)
