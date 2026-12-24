# Bài 7. API Gateway và BFF

## Mục tiêu

- Biết gateway làm gì và **không** làm gì.
- Đọc được bảng định tuyến, cách chuyển tiếp request, cách trả 502 khi service tắt.
- Hiểu mẫu BFF qua dashboard sinh viên: một lời gọi, bốn service, và cách xử lý khi một service không trả lời.
- So sánh gộp dữ liệu ở gateway với gộp ở trình duyệt.

## Đọc code

Thư mục: `services/gateway/src/gateway/`.

1. `main.py`: tạo app, HTTP client dùng chung, CORS, gắn router.
2. `routes.py`: bảng định tuyến.
3. `proxy.py`: chuyển tiếp một request.
4. `security.py`, `errors.py`: kiểm tra JWT, lỗi JSON chung.
5. `dashboard.py`: BFF cho màn Tổng quan của sinh viên.
6. `docs.py`: Swagger chung (bài 2).
7. `requestid.py`: mã `X-Request-ID` cho mỗi request, log có mã (mục 7).

## 1. Gateway làm gì, không làm gì

| Làm | Không làm |
|---|---|
| Cửa vào duy nhất `/api/...` cho web và app | Không có database |
| Kiểm tra JWT hợp lệ cho mọi tiền tố trừ `/api/auth` | Không kiểm tra vai trò cho request chuyển tiếp: service tự lo |
| Chuyển request tới đúng service theo tiền tố | Không sửa body hay lỗi của service: trả nguyên văn |
| Trả 502 khi service không trả lời | Không chứa quy tắc nghiệp vụ |
| Gộp dữ liệu cho dashboard sinh viên (BFF) | |
| Swagger chung của cả hệ thống | |

Giữ gateway "mỏng" là có chủ đích: nghiệp vụ nằm ở service, gateway chỉ lo những việc chung cho mọi service. Gateway béo dần lên là dấu hiệu nghiệp vụ đang rò rỉ ra khỏi service.

## 2. Bảng định tuyến

```python
# (public prefix, service name, Settings attribute holding the service URL, token required at the gateway)
ROUTES: list[tuple[str, str, str, bool]] = [
    ("/api/auth", "auth-service", "auth_service_url", False),
    ("/api/users", "auth-service", "auth_service_url", True),
    ("/api/classes", "class-service", "class_service_url", True),
    ("/api/exercises", "exercise-service", "exercise_service_url", True),
    ("/api/submissions", "exercise-service", "exercise_service_url", True),
    ("/api/topics", "learning-service", "learning_service_url", True),
    ("/api/questions", "learning-service", "learning_service_url", True),
    ("/api/practice", "learning-service", "learning_service_url", True),
    ("/api/vocabularies", "learning-service", "learning_service_url", True),
    ("/api/streak", "learning-service", "learning_service_url", True),
    ("/api/ranking", "learning-service", "learning_service_url", True),
    ("/api/notifications", "notification-service", "notification_service_url", True),
]
```

- `/api/auth` không cần token: chưa đăng nhập thì lấy đâu ra token.
- Với mỗi tiền tố, `build_router()` đăng ký hai route: chính tiền tố và `tiền tố/{path:path}`, cho mọi method `GET, POST, PUT, PATCH, DELETE`.
- Gateway bỏ `/api` trước khi chuyển: `/api/users/me` tới Auth Service thành `/users/me`.
- Địa chỉ service đọc từ biến môi trường (`AUTH_SERVICE_URL=http://auth-service:8081`…), không viết cứng trong code.

Thêm một service mới vào hệ thống thì phía gateway chỉ cần thêm một dòng vào bảng này và một biến địa chỉ trong `config.py`.

## 3. Chuyển tiếp một request

```python
FORWARDED_HEADERS = {"authorization", "content-type", "accept", "accept-language"}
...
    url = f"{base_url}{path}"
    if request.url.query:
        url = f"{url}?{request.url.query}"
    headers = {name: value for name, value in request.headers.items() if name in FORWARDED_HEADERS}
    headers.update(requestid.header())  # the services log the same id as the gateway
    try:
        upstream = await client.request(request.method, url, headers=headers, content=await request.body())
    except httpx.HTTPError:
        raise GatewayError(502, f"{service} is unavailable") from None
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers={name: value for name, value in upstream.headers.items() if name in RETURNED_HEADERS},
        media_type=upstream.headers.get("content-type"),
    )
```

- Giữ nguyên method, query string và body; chỉ chuyển **4 header** cần thiết, cộng `X-Request-ID` (mục 7). Header khác (Host, cookie…) dừng ở gateway.
- Service trả gì (kể cả lỗi 400, 403, 409), gateway trả lại y nguyên.
- Không kết nối được, hoặc quá thời gian chờ (`REQUEST_TIMEOUT_SECONDS`, mặc định 15 giây): **502** `"<service> is unavailable"`.
- Chiều về, gateway giữ body, mã trạng thái, `Content-Type` và một **danh sách header được phép** (`RETURNED_HEADERS`): `Content-Disposition` (tên file tải về, ví dụ file Excel mẫu), `Cache-Control`, `Location`, `Retry-After` (số giây phải chờ khi đăng nhập sai quá nhiều lần). Header khác của service dừng ở gateway, để chi tiết bên trong hệ thống không lộ ra ngoài.

**Một HTTP client dùng chung**: `main.py` tạo một `httpx.AsyncClient` khi app khởi động (`lifespan`) và dùng cho mọi lời gọi. Client giữ sẵn các kết nối (connection pool), không phải mở kết nối mới cho từng request.

**Bất đồng bộ**: các hàm xử lý là `async def`. Trong lúc chờ một service trả lời, gateway phục vụ được request khác, nên một gateway nhỏ vẫn chịu được nhiều request cùng lúc.

## 4. Lỗi chung

```python
def error_response(status: int, message: str, path: str) -> JSONResponse:
    body = {"status": status, "error": HTTPStatus(status).phrase, "message": message, "path": path}
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return JSONResponse(status_code=status, content=body, headers=headers)
```

| Mã | Thông báo | Khi nào |
|---|---|---|
| 401 | `Authentication required` | Không có token |
| 401 | `Invalid or expired token` | Token sai chữ ký, sai `iss`, hết hạn, thiếu `role` |
| 403 | `You do not have permission to perform this action` | Sai vai trò ở API của chính gateway (dashboard chỉ cho STUDENT) |
| 404 | `Not Found` | Đường dẫn không thuộc tiền tố nào |
| 400 | `Invalid request` | Request tới API của chính gateway bị sai dạng |
| 502 | `<service> is unavailable` | Service không trả lời |
| 500 | `Internal server error` | Lỗi không lường trước (có ghi log) |

Dạng JSON này giống hệt `ApiError` của các service Java, nên client chỉ cần một cách đọc lỗi.

## 5. BFF: dashboard sinh viên

Màn Tổng quan của sinh viên cần: thông tin người dùng (Auth), số lớp (Class), số bài cần làm (Exercise), streak, điểm và hạng tuần (Learning). Nếu app tự gọi thì mất 5 lượt đi về qua mạng di động. Gateway gom lại thành **một** API:

```python
headers = {"authorization": request.headers["authorization"]}
try:
    me, classes, pending, progress = await asyncio.gather(
        client.get(f"{settings.auth_service_url}/users/me", headers=headers),
        count_classes(client, settings, headers),
        count_pending_exercises(client, settings, headers),
        learning_progress(client, settings, headers),
    )
except httpx.HTTPError:
    raise GatewayError(502, "auth-service is unavailable") from None
```

`asyncio.gather` chạy các lời gọi **song song**; trong `learning_progress` lại có thêm một `gather` cho 2 lời gọi tới Learning Service. Tổng cộng 5 lời gọi chạy cùng lúc, nên thời gian chờ bằng lời gọi chậm nhất chứ không phải tổng các lời gọi.

| Trường | Lấy từ | Service tắt thì |
|---|---|---|
| `student` | Auth `GET /users/me` | **cả API trả 502**: không có người dùng thì màn hình vô nghĩa |
| `classes` | Class `GET /classes`, đếm | `null` |
| `pendingExercises` | Exercise `GET /exercises`, đếm bài chưa nộp và chưa quá hạn | `null` |
| `streak` | Learning `GET /streak` | `null` |
| `points`, `weeklyRank` | Learning `GET /ranking/weekly?limit=0` (`me`) | `null` |

Mỗi hàm phụ tự bắt lỗi và trả `None`:

```python
try:  # count_classes
    response = await client.get(f"{settings.class_service_url}/classes", headers=headers)
except httpx.HTTPError:
    return None
return len(response.json()) if response.status_code == 200 else None
```

Web và app hiện `—` cho ô nào là `null`, phần còn lại vẫn dùng được. Học viên đã thấy điều này ở bài 0 khi tắt Class Service.

### Gộp ở gateway hay gộp ở trình duyệt?

Dashboard của **giảng viên** và **admin** không có BFF: web tự gọi song song nhiều API rồi ghép (`Promise.all` trong `DashboardPage.tsx`). Cả hai cách đều có trong dự án để so sánh:

| | BFF ở gateway (sinh viên) | Ghép ở client (giảng viên, admin) |
|---|---|---|
| Số lượt đi về qua mạng của client | 1 | 2 đến 3 |
| Hợp với | Điện thoại, mạng chậm; màn hình xem nhiều lần | Trình duyệt máy tính, ít người dùng |
| Chỗ sửa khi màn hình đổi | Gateway và client | Chỉ client |
| Xử lý service tắt | Gateway quyết định, mọi client giống nhau | Mỗi client tự quyết định |

## 6. Web gọi gateway thế nào

Trình duyệt mở http://nambede.dev.localhost; container `web` (nginx) vừa phục vụ trang React, vừa chuyển mọi `/api/...` tới gateway:

```nginx
location /api/ {
    proxy_pass $gateway;   # http://gateway:8000, giữ nguyên đường dẫn /api/...
    ...
}
```

Trang web và API **cùng một địa chỉ gốc** nên trình duyệt không cần CORS. CORS ở gateway (`CORS_ORIGINS`) chỉ dành cho lúc chạy giao diện bằng `npm run dev` ở cổng 5173. App Android gọi thẳng gateway ở `http://10.0.2.2:8000/api/`.

## 7. Mã request: `X-Request-ID`

Một thao tác của người dùng có thể đi qua bốn, năm service. Khi có lỗi, phải tìm được mọi dòng log của **đúng** thao tác đó. Gateway gán cho mỗi request một mã (`requestid.py`):

```python
@app.middleware("http")
async def request_id(request: Request, call_next):
    token = use(request.headers.get(HEADER))   # keep a well-formed id from the client, otherwise a new one
    ...
    response.headers[HEADER] = current()
```

- Mã nằm trong một `ContextVar` của Python, nên mọi dòng log trong lúc xử lý request đó đều tự có mã (bộ lọc log thêm `request_id` vào từng dòng).
- `proxy.py` và `dashboard.py` gửi kèm header `X-Request-ID` khi gọi service. Service nhận lại mã, ghi vào log của mình và gửi tiếp khi gọi service khác (Spring: `RequestIdFilter` đặt mã vào MDC của log, `RestClient` có interceptor gửi tiếp). Sự kiện qua RabbitMQ mang mã trong trường `requestId`, nên bên nhận cũng log đúng mã đó.
- Client nhận lại mã trong header của câu trả lời, kể cả khi lỗi. Báo lỗi kèm mã là đủ để tìm: `docker compose logs | grep <mã>`.

Hệ thống lớn thường dùng **distributed tracing** (OpenTelemetry, Jaeger) để làm việc này và đo cả thời gian từng chặng; `X-Request-ID` là phiên bản đơn giản nhất của cùng ý tưởng.

## 8. Test

| File | Số test | Nội dung |
|---|---|---|
| `tests/test_gateway.py` | 16 | `/api/health` công khai; 401 kèm JSON đầy đủ; token sai khóa, hết hạn; request được chuyển với đủ token, query, body; đăng nhập không cần token; lỗi của service trả nguyên văn; service tắt thì 502; dashboard gộp đủ 4 service; dashboard khi 3 service tắt vẫn trả 200 với các ô `null`; vai trò khác STUDENT bị 403; tên file tải về và `Retry-After` được giữ; `/api/notifications` tới Notification Service; `X-Request-ID` được tạo, giữ, chuyển sang service |
| `tests/test_docs.py` | 6 | Swagger chung: bản mô tả được sửa server thành `/api`, chỉ giữ đường dẫn có định tuyến, service tắt thì 502 |

Các service phía sau được giả lập bằng **respx**: test khai báo "gọi `http://class.test/classes` thì trả thế này", không cần service nào chạy thật.

## Thực hành

1. `docker compose stop class-service`. Gọi `GET /api/classes` bằng token sinh viên: đọc body 502. Gọi `GET /api/dashboard/student`: ô nào `null`? Bật lại.
2. `docker compose stop auth-service`. Dashboard trả gì? Vì sao khác với trường hợp 1? Bật lại.
3. Đo thời gian dashboard: `curl -s -o /dev/null -w '%{time_total}\n' http://localhost:8000/api/dashboard/student -H "Authorization: Bearer $TOKEN"`. So với tổng thời gian gọi lần lượt 5 API kia.
4. Tạm sửa `FORWARDED_HEADERS`, bỏ `"authorization"`. Build lại gateway (`docker compose up -d --build gateway`), gọi `GET /api/classes`: ai trả 401, gateway hay Class Service? Hoàn tác.
5. Viết một test mới trong `test_gateway.py`: gọi đường dẫn không thuộc tiền tố nào (`/api/payments`) phải nhận 404 JSON.
6. Giao một bài tập trên web của giảng viên, mở DevTools tab Network, chép header `X-Request-ID` của request `POST /api/exercises`. Chạy `docker compose logs | grep <mã>`: request đi qua những service nào, theo thứ tự nào? Dòng nào đến sau cùng, và vì sao nó đến sau một chút?

## Câu hỏi ôn tập

1. Vì sao gateway không kiểm tra vai trò cho các request chuyển tiếp?
2. Vì sao dashboard trả 502 khi Auth Service tắt, nhưng chỉ `null` khi Class Service tắt?
3. `asyncio.gather` giúp gì cho dashboard?
4. Khi nào nên làm BFF, khi nào để client tự ghép?
5. Gateway là một điểm hỏng duy nhất (single point of failure). Hệ thống thật xử lý chuyện này thế nào?
