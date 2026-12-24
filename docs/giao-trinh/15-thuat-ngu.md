# Thuật ngữ và câu hỏi thường gặp

## Thuật ngữ

| Thuật ngữ | Nghĩa trong dự án |
|---|---|
| **SOA** (Service-Oriented Architecture) | Kiến trúc chia hệ thống thành các service theo nghiệp vụ, mỗi service giữ dữ liệu riêng và hợp tác qua API |
| **Service** | Một tiến trình chạy riêng, lo một nghiệp vụ: Auth, Class, Exercise, Learning |
| **API Gateway** | Cửa vào duy nhất của client (`:8000`, đường dẫn `/api/...`), chuyển request tới đúng service |
| **BFF** (Backend For Frontend) | API được may riêng cho một màn hình, gộp dữ liệu từ nhiều service. Ví dụ `GET /api/dashboard/student` |
| **REST** | Kiểu thiết kế API dựa trên HTTP: tài nguyên là đường dẫn (`/classes/5`), hành động là method (GET, POST, PUT, DELETE) |
| **JSON** | Định dạng dữ liệu mọi API trong dự án dùng |
| **JWT** (JSON Web Token) | Chuỗi gồm 3 phần `header.payload.chữ ký`, chứa id, email, vai trò của người dùng; ai có khóa bí mật thì kiểm tra được token có bị sửa không |
| **HS256** | Thuật toán ký JWT bằng một khóa bí mật dùng chung; NamBeDe dùng tới Phase 11 |
| **RS256** | Thuật toán ký JWT bằng khóa riêng RSA, kiểm tra bằng khóa công khai; chỉ Auth Service ký được |
| **JWKS** (JWK Set) | Danh sách khóa công khai dạng JSON; Auth Service công bố ở `/.well-known/jwks.json` |
| **`token_version`** | Phiên bản phiên đăng nhập của người dùng; tăng khi bị khóa hay đổi vai trò, làm mọi token cũ hết dùng được |
| **Claim** | Một trường trong payload của JWT: `sub` (id người dùng), `role`, `exp` (hết hạn)… |
| **Bearer token** | Cách gửi token trong header: `Authorization: Bearer <token>` |
| **401 / 403** | 401: chưa đăng nhập hoặc token sai, hết hạn. 403: đã đăng nhập nhưng không đủ quyền |
| **409** | Xung đột với dữ liệu đang có: email đã đăng ký, đã ở trong lớp, đã nộp bài… |
| **502 Bad Gateway** | Gateway (hoặc service) không gọi được service phía sau vì nó đang tắt hay lỗi |
| **Snapshot (bản sao)** | Exercise Service chép nội dung câu hỏi lúc giao bài, để sửa ngân hàng sau đó không đổi bài đã giao |
| **Migration** | Script tạo và sửa bảng theo phiên bản: Flyway (`V1__init.sql`) cho Spring, Alembic cho FastAPI |
| **Healthcheck** | Lệnh Docker chạy định kỳ để biết container còn khỏe; `docker compose up --wait` chờ tới khi tất cả healthy |
| **Container, image** | Image là bản đóng gói ứng dụng cùng môi trường chạy; container là một image đang chạy |
| **Docker Compose** | Công cụ chạy nhiều container cùng lúc theo `docker-compose.yml` |
| **Swagger / OpenAPI** | OpenAPI là bản mô tả API bằng JSON; Swagger UI là trang web đọc bản mô tả đó để xem và gọi thử API |
| **Idempotent** | Gọi nhiều lần cho cùng kết quả như gọi một lần. Ví dụ báo điểm một bài làm nhiều lần chỉ được cộng một lần |
| **Streak** | Chuỗi ngày học liên tiếp, tính theo giờ Việt Nam |
| **FREE / VIP** | Gói tài khoản; quyết định số câu tối đa mỗi lượt luyện tập (20 / 50) |
| **CI** (Continuous Integration) | Tự động build và test mỗi lần push, ở đây là pipeline GitLab trong `.gitlab-ci.yml` |
| **Smoke test** | Bài kiểm tra nhanh "có chạy không": `make smoke` đăng nhập app và mở từng màn |
| **Emulator, AVD** | Máy ảo Android chạy trên máy tính; AVD là cấu hình một máy ảo |
| **R8** | Công cụ thu gọn mã Android ở bản release |

## Câu hỏi thường gặp

**Vì sao không gọi thẳng từng service từ web cho nhanh?**
Mỗi service đều mở cổng ra máy để học viên quan sát, nhưng client thật chỉ được biết gateway. Gọi thẳng thì client phải biết địa chỉ từng service, và mỗi lần đổi cấu trúc service là phải sửa client (bài 1, bài 7).

**Gateway đã kiểm tra JWT, sao service còn kiểm tra lại?**
Vì service không nên tin bất kỳ ai gọi tới nó, kể cả gateway: có thể có ai đó gọi thẳng vào cổng của service. Kiểm tra JWT rất rẻ (chỉ tính lại chữ ký), không cần hỏi Auth Service (bài 3).

**Một service tắt thì cả hệ thống có sập không?**
Không. Màn nào cần service đó thì báo lỗi riêng; dashboard vẫn hiện phần lấy được từ các service còn lại. Thử ở bài 0 (thực hành 2) và bài 8.

**Sao không dùng một database cho đơn giản?**
Được, và với hệ thống nhỏ đó thường là lựa chọn hợp lý. Dự án tách database để học cách các service giữ ranh giới dữ liệu (bài 9).

**Đổi khóa ký token thì sao?**
Khóa riêng nằm trong bảng `signing_keys` của `auth_db`. Thêm một khóa mới (mới nhất sẽ ký) thì token cũ vẫn hợp lệ, vì JWK Set công bố mọi khóa còn trong bảng và các service tự đọc lại khi gặp `kid` mới. Xóa khóa cũ khỏi bảng thì token ký bằng nó hết dùng được. `docker compose down -v` tạo khóa mới cùng database mới.

**Muốn xóa sạch dữ liệu để demo lại?**
`docker compose down -v` rồi `make deploy`: database được tạo lại, dữ liệu demo được nạp lại.

**`make` không chạy trên Windows?**
Dùng `py scripts\deploy.py <lệnh>` với cùng các lệnh: `status`, `install`, `deploy` (bỏ trống), `android`, `smoke`, `stop`. Cài đặt lần đầu dùng `scripts\install.cmd`.
