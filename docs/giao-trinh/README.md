# Giáo trình: học kiến trúc hướng dịch vụ (SOA) qua dự án NamBeDe

NamBeDe là hệ thống học tập cho sinh viên Trường Đại học Quy Nhơn: giảng viên tạo lớp, soạn ngân hàng câu hỏi, giao bài tập; sinh viên làm bài, luyện tập, ôn từ vựng và thi đua trên bảng xếp hạng tuần. Hệ thống gồm **4 service**, **1 API Gateway**, **web React** và **ứng dụng Android**, tất cả chạy bằng Docker.

Giáo trình này dùng chính mã nguồn của NamBeDe để học: mỗi bài giải thích một ý tưởng, chỉ ra đúng file đang làm điều đó, rồi cho học viên tự chạy, tự thử và tự sửa.

## Dành cho ai

- Sinh viên đã biết lập trình cơ bản (biến, hàm, lớp, HTTP là gì), dùng được dòng lệnh và Git ở mức `clone`, `commit`.
- Chưa cần biết Spring Boot, FastAPI, React hay Jetpack Compose: bài nào dùng tới thì giải thích phần cần thiết.

## Học xong, học viên làm được gì

- Giải thích vì sao hệ thống được chia thành nhiều service, vì sao mỗi service giữ database riêng, vì sao client chỉ gọi qua gateway.
- Lần theo một request từ app Android tới database rồi quay về, qua gateway và các service.
- Dùng Swagger và curl để thử mọi API; hiểu JWT được tạo và kiểm tra thế nào trên nhiều service.
- Đọc, sửa, viết test cho một service Spring Boot và một service FastAPI.
- Thiết kế lời gọi giữa các service và quyết định hệ thống làm gì khi một service tắt.
- Cài môi trường, kiểm tra, triển khai và dừng hệ thống trên Windows, macOS, Linux bằng một lệnh.

## Lộ trình

| Bài | Nội dung | Thời lượng gợi ý |
|---|---|---|
| [0. Chuẩn bị và chạy hệ thống](00-chuan-bi.md) | Cài môi trường, `make status`, `make deploy`, dữ liệu demo, dạo một vòng web và app | 1 buổi |
| [1. Kiến trúc SOA của NamBeDe](01-kien-truc-soa.md) | Service, gateway, BFF, database riêng, REST; so sánh với ứng dụng nguyên khối | 1 buổi |
| [2. Khám phá API bằng Swagger và curl](02-swagger-va-curl.md) | Swagger chung ở gateway, đăng nhập lấy token, gọi thử từng API | 1 buổi |
| [3. Xác thực bằng JWT trên nhiều service](03-jwt.md) | Token gồm gì, ai tạo (RS256), ai kiểm tra (JWKS), phân quyền theo vai trò, thu hồi phiên | 1 buổi |
| [4. Giải phẫu một service Spring Boot](04-spring-boot-service.md) | Class Service: controller, service, repository, entity, migration, lỗi, test | 2 buổi |
| [5. Exercise Service: gọi service khác](05-exercise-service.md) | Bản sao câu hỏi, kiểm tra thành viên lớp, chấm điểm, báo điểm bằng sự kiện qua outbox | 1 buổi |
| [6. Giải phẫu một service FastAPI](06-fastapi-service.md) | Learning Service: router, schema, SQLAlchemy, Alembic, luyện tập, streak, xếp hạng | 2 buổi |
| [7. API Gateway và BFF](07-gateway-bff.md) | Định tuyến theo tiền tố, kiểm tra JWT, lỗi 502, dashboard gộp 4 service | 1 buổi |
| [8. Giao tiếp giữa các service](08-giao-tiep-giua-service.md) | Bảng mọi lời gọi, chuyển tiếp token, khi một service tắt thì sao; sự kiện qua RabbitMQ, dead-letter queue | 1 buổi |
| [9. Dữ liệu trong hệ thống SOA](09-du-lieu.md) | Mỗi service một database, tham chiếu chéo không khóa ngoại, dọn dữ liệu khi xóa người dùng, migration, thời gian | 1 buổi |
| [10. Web React](10-web-react.md) | Router theo vai trò, phiên đăng nhập, gọi API, trang theo vai trò | 1 buổi |
| [11. Ứng dụng Android](11-android.md) | Compose, ViewModel, Retrofit, phiên đăng nhập, test ảnh màn hình | 1 buổi |
| [12. Kiểm thử và CI](12-kiem-thu-ci.md) | Test từng thành phần, viết test mới, pipeline GitLab | 1 buổi |
| [13. Docker và triển khai](13-docker-trien-khai.md) | Dockerfile, Compose, healthcheck, `deploy.py`: install, status, deploy | 1 buổi |
| [Bài tập lớn](14-bai-tap.md) | Bài tập từ dễ tới khó, có tiêu chí hoàn thành | tự chọn |
| [Thuật ngữ và câu hỏi thường gặp](15-thuat-ngu.md) | Tra cứu nhanh | |

Thứ tự gợi ý: bài 0 đến 3 là nền tảng, nên học trước. Sau đó có thể đi theo nhánh mình quan tâm: backend Java (4, 5), backend Python (6), kiến trúc (7, 8, 9), client (10, 11), vận hành (12, 13).

## Mỗi bài gồm gì

- **Mục tiêu**: học xong bài thì làm được gì.
- **Đọc code**: các file cần mở, theo thứ tự nên đọc.
- **Giải thích**: ý tưởng và cách code hiện thực nó, kèm sơ đồ.
- **Thực hành**: lệnh chạy được ngay trên máy đã deploy.
- **Câu hỏi ôn tập**: để tự kiểm tra, phần lớn trả lời được bằng cách đọc code hoặc thử.

## Tài liệu đi kèm

- [Hướng dẫn cài đặt, demo và kiểm thử](../HUONG-DAN.md): cách dùng hệ thống theo từng vai trò, có ảnh màn hình.
- [Danh sách API](../API.md): mọi endpoint qua gateway, quyền, body, JSON mẫu, mã lỗi.
- README trong từng thư mục `services/<tên service>/`, `android/`: chi tiết riêng của từng thành phần.
- Swagger chung ở gateway: http://localhost:8000/docs, thử trực tiếp mọi API (bài 2).

## Xem dự án lớn lên qua từng giai đoạn

Dự án được làm theo từng phase, mỗi phase thêm một chức năng chạy được từ đầu đến cuối. Muốn xem mã nguồn ở cuối một phase:

```bash
git switch --detach <commit>   # ví dụ: git switch --detach d53c76b
git switch main                # quay về bản mới nhất
```

| Phase | Commit | Thêm gì |
|---|---|---|
| 1 | `afcc3af` | Hạ tầng Docker, gateway, Auth Service, khung 3 service còn lại, web đăng nhập và quản lý người dùng |
| 2 | `4d5e392` | Class Service: lớp học, mã lớp, tham gia và rời lớp |
| Giao diện | `84f695b` | Giao diện theo nhận diện Trường Đại học Quy Nhơn, chế độ sáng / tối |
| 3 | `d53c76b` | Learning Service: chủ đề, ngân hàng câu hỏi trắc nghiệm |
| 4 | `ff349f8` | Exercise Service: giao bài (sao chép câu hỏi), làm bài, chấm điểm |
| 5 | `38f27b2` | Luyện tập FREE / VIP, sổ từ vựng, streak, điểm, xếp hạng tuần; dashboard gộp 4 service |
| 6 | `c9724e5` | Trang tài khoản, nhập câu hỏi từ Excel, tải trang theo nhu cầu |
| 7 | `cb321dc` | Ứng dụng Android cho sinh viên; tài liệu hướng dẫn và API |
| 8 | `1e83760` | Android thêm từ vựng và tài khoản, bản release R8, script dữ liệu demo, CI |
| Triển khai | `d825bd1` | Triển khai bằng một lệnh, tự kiểm tra app trên máy ảo |
| Cài đặt | `1fbb29f` | Cài môi trường cho máy mới bằng một lệnh |
| Kiểm tra | `4f06731` | `make status`: kiểm tra đủ mới deploy |
| Tài liệu | `2ad16da` | Swagger chung cho cả hệ thống, giáo trình này |
| 9 | `ab63ee3` | Sửa lỗi và bảo mật: mật khẩu 72 byte, tên file tải về, sao lưu Android, test web, cổng chỉ mở trên `127.0.0.1`, chặn đăng nhập sai nhiều lần |
| 10 | `4b1ee32` | Sự kiện qua RabbitMQ: outbox, `exercise.submitted`, `user.deleted`, dead-letter queue, kiểm thử toàn hệ thống |
| 11 | `99103da` | Notification Service, chuông thông báo trên web, `X-Request-ID` qua mọi service, kiểm thử toàn hệ thống trong CI |
| 12 | bản mới nhất | JWT ký RS256 và JWKS (bỏ khóa chung `JWT_SECRET`), thu hồi phiên bằng `token_version` |

So sánh hai phase để thấy một chức năng được thêm vào thế nào, ví dụ phase 4 so với phase 3: `git diff --stat d53c76b ff349f8`.
