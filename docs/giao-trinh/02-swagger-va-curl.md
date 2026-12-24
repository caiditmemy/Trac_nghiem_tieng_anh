# Bài 2. Khám phá API bằng Swagger và curl

## Mục tiêu

- Mở Swagger chung của hệ thống, đọc được mô tả API của từng service.
- Đăng nhập lấy token, dùng token gọi thử API ngay trên trình duyệt.
- Gọi lại đúng các API đó bằng `curl`, hiểu mỗi phần của một request HTTP.
- Đọc được mã lỗi và thân lỗi JSON chung của cả hệ thống.

## Đọc code

1. [`services/gateway/src/gateway/docs.py`](../../services/gateway/src/gateway/docs.py): trang Swagger chung và cách gateway lấy, sửa bản mô tả API của từng service.
2. [`services/class-service/.../config/OpenApiConfig.java`](../../services/class-service/src/main/java/vn/edu/qnu/st/nambede/classroom/config/OpenApiConfig.java): service Spring Boot tự sinh bản mô tả API bằng springdoc.
3. [`services/class-service/.../classes/ClassController.java`](../../services/class-service/src/main/java/vn/edu/qnu/st/nambede/classroom/classes/ClassController.java): `@Tag`, `@Operation` cho tên nhóm và mô tả từng API.

## 1. OpenAPI và Swagger

- **OpenAPI** là một tài liệu JSON mô tả API: có những đường dẫn nào, mỗi đường dẫn nhận body gì, trả gì, cần xác thực ra sao.
- **Swagger UI** là trang web đọc tài liệu đó, hiện thành danh sách API có nút **Try it out** để gọi thử.

Không ai viết tay tài liệu OpenAPI ở đây: mỗi service **tự sinh** từ code.

| Service | Sinh bằng | Tài liệu OpenAPI | Swagger riêng |
|---|---|---|---|
| Auth, Class, Exercise (Spring Boot) | thư viện springdoc, đọc controller và DTO | `/v3/api-docs` | http://localhost:8081/swagger-ui.html (đổi 8082, 8083) |
| Learning, Gateway (FastAPI) | FastAPI có sẵn, đọc route và pydantic schema | `/openapi.json` | http://localhost:8084/docs |

Học viên **nên dùng Swagger chung ở gateway**: http://localhost:8000/docs (hoặc http://nambede.dev.localhost/api/docs).

## 2. Swagger chung ở gateway

![Swagger chung: menu chọn service ở trên cùng](../images/swagger-trang-chung.png)

- Menu **Select a definition** ở góc trên chọn xem API của gateway hoặc của một trong 5 service.
- Ô **Servers** ghi `/api - Qua API Gateway`: mọi lần bấm Try it out đều gọi **qua gateway**, đúng đường đi của web và app.
- Mỗi nhóm (tag) là một mảng nghiệp vụ, mỗi dòng có mô tả tiếng Việt và vai trò được gọi (ADMIN, TEACHER, STUDENT).
- Biểu tượng ổ khóa cạnh API nghĩa là API cần token.

Gateway làm việc này trong `docs.py`: với mỗi service, gateway tải tài liệu OpenAPI của service đó rồi sửa hai chỗ trước khi đưa cho trình duyệt.

```python
prefixes = routed_prefixes(service)   # ví dụ /auth và /users cho auth-service
spec["paths"] = {
    path: item
    for path, item in spec.get("paths", {}).items()
    if any(path == prefix or path.startswith(prefix + "/") for prefix in prefixes)
}
spec["servers"] = [{"url": "/api", "description": "Qua API Gateway, như web và app gọi"}]
```

- Chỉ giữ đường dẫn mà gateway có định tuyến. Đường dẫn chỉ dùng bên trong (ví dụ `GET /health` của từng service) không hiện ra, vì gọi qua gateway sẽ không tới.
- Đổi server thành `/api`, nên `/classes` trong tài liệu của Class Service được gọi thành `/api/classes` trên gateway.

## 3. Đăng nhập và Authorize

1. Chọn **Auth Service** ở menu. Mở `POST /auth/login`, bấm **Try it out**, sửa body:

   ```json
   {"email": "student1@nambede.local", "password": "Student@123"}
   ```

2. Bấm **Execute**. Swagger hiện lệnh `curl` tương ứng, địa chỉ đã gọi và kết quả có `accessToken`:

   ![Đăng nhập trong Swagger](../images/swagger-dang-nhap.png)

3. Chép giá trị `accessToken` (không có dấu ngoặc kép). Bấm **Authorize** ở đầu trang, dán vào ô **Value**, bấm **Authorize** rồi **Close**.

   ![Hộp Authorize](../images/swagger-authorize.png)

4. Chuyển sang **Class Service**, mở `GET /classes`, **Try it out**, **Execute**: được danh sách lớp của student1. Không cần dán lại token: mọi service đặt cùng một tên cho kiểu xác thực (`bearerAuth`), Swagger nhớ token theo tên đó, kể cả khi tải lại trang.

   ![Gọi GET /classes với token](../images/swagger-goi-lop.png)

Thử thêm với cùng token sinh viên:

| Service | API | Kết quả mong đợi |
|---|---|---|
| Learning | `GET /practice/limit` | `{"accountType": "FREE", "maxQuestions": 20, ...}` |
| Learning | `GET /ranking/weekly` | Top 10 tuần và `me` (hạng của chính mình) |
| Gateway | `GET /api/dashboard/student` | Tổng quan gộp từ 4 service (bài 7) |
| Auth | `GET /users` | **403**: sinh viên không được xem danh sách người dùng |
| Learning | `GET /questions` | **403**: sinh viên không được xem ngân hàng câu hỏi (lộ đáp án) |

Đăng nhập lại bằng `teacher1@nambede.local` / `Teacher@123` (bấm **Authorize** → **Logout** để xóa token cũ), thử `GET /questions` và `POST /classes`.

## 4. Gọi bằng curl

Swagger tiện để thử, nhưng `curl` cho thấy rõ từng phần của request. Chạy trong terminal:

```bash
G=http://localhost:8000/api

# 1. Đăng nhập: POST, header Content-Type, body JSON
curl -s -X POST $G/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"student1@nambede.local","password":"Student@123"}'

# 2. Lưu token vào biến (dùng python3 để đọc JSON)
TOKEN=$(curl -s -X POST $G/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"student1@nambede.local","password":"Student@123"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["accessToken"])')

# 3. Gọi API cần token: header Authorization: Bearer <token>
curl -s $G/classes -H "Authorization: Bearer $TOKEN"

# 4. Xem cả dòng trạng thái và header: thêm -i
curl -si $G/users -H "Authorization: Bearer $TOKEN" | head -1     # HTTP/1.1 403 Forbidden
```

Trên Windows (PowerShell), dùng `curl.exe` thay cho `curl` và đặt body trong dấu nháy đơn như trên; hoặc gọi bằng Swagger cho gọn.

Một request HTTP gồm: **method** (`GET`, `POST`, `PUT`, `DELETE`), **đường dẫn** (`/api/classes`), **header** (`Authorization`, `Content-Type`), **body** (JSON, có hoặc không). Response gồm: **mã trạng thái** (200, 201, 204, 400…), **header**, **body**.

## 5. Mã trạng thái và thân lỗi chung

Mọi lỗi trong hệ thống, dù do gateway, service Java hay service Python trả, đều có cùng dạng:

```json
{"status": 403, "error": "Forbidden", "message": "You do not have permission to perform this action", "path": "/users"}
```

| Mã | Khi nào | Ví dụ |
|---|---|---|
| 200 | Thành công, có dữ liệu | `GET /classes` |
| 201 | Đã tạo mới | `POST /classes`, `POST /auth/register` |
| 204 | Thành công, không có body | `DELETE /classes/{id}`, đổi mật khẩu |
| 400 | Dữ liệu gửi lên sai | thiếu `name` khi tạo lớp; mật khẩu dưới 6 ký tự |
| 401 | Chưa đăng nhập, token sai hoặc hết hạn | gọi `/api/classes` không kèm token |
| 403 | Đã đăng nhập nhưng không đủ quyền | sinh viên gọi `GET /users` |
| 404 | Không tìm thấy | mã lớp không tồn tại |
| 409 | Xung đột với dữ liệu đang có | email đã đăng ký; đã ở trong lớp; nộp bài lần hai |
| 502 | Gateway không gọi được service phía sau | service đang tắt (bài 8) |

Mỗi service tự đổi lỗi thành dạng chung này: Spring dùng `GlobalExceptionHandler` (`@RestControllerAdvice`), FastAPI dùng các hàm trong `errors.py`. Riêng lỗi kiểm tra dữ liệu, FastAPI mặc định trả 422; dự án đổi về **400** cho giống phía Java.

## 6. Thêm mô tả cho một API mới

- **Spring**: thêm `@Operation(summary = "...")` phía trên phương thức trong controller; nhóm là `@Tag` trên lớp controller.
- **FastAPI**: thêm `summary="..."` vào decorator, ví dụ `@router.get("", summary="Danh sách chủ đề...")`; nhóm là `tags=[...]` của `APIRouter`.

Build lại service (`docker compose up -d --build class-service`) rồi tải lại trang Swagger.

## Thực hành

1. Trong Swagger, đăng nhập `student1`, lấy `GET /practice/limit`. Đăng nhập admin, dùng `PUT /users/{id}/account-type` chuyển student1 sang VIP, đăng nhập lại student1: giới hạn đổi thành bao nhiêu? Đổi lại FREE.
2. Bằng curl: gọi `GET /api/classes` không kèm token, rồi kèm một token bị sửa một ký tự. Hai thân lỗi khác nhau ở đâu?
3. Mở trực tiếp http://localhost:8000/api/docs/learning-service.json và http://localhost:8084/openapi.json. Đếm số đường dẫn mỗi bên. Đường dẫn nào bị gateway bỏ đi, vì sao?
4. Thêm `@Operation(summary = "...")` mới cho một API của Class Service, build lại, kiểm tra trên Swagger.

## Câu hỏi ôn tập

1. OpenAPI và Swagger UI khác nhau thế nào?
2. Vì sao trong Swagger chung, server là `/api` chứ không phải `http://localhost:8082`?
3. Vì sao chỉ cần bấm Authorize một lần cho cả 5 service?
4. 401 và 403 khác nhau thế nào? Cho mỗi mã một ví dụ trong NamBeDe.
