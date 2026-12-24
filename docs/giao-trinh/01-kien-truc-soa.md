# Bài 1. Kiến trúc SOA của NamBeDe

## Mục tiêu

- Nói được SOA là gì và NamBeDe chia hệ thống thành những service nào, mỗi service lo việc gì.
- Giải thích ba quy tắc chính của dự án: client chỉ gọi gateway, mỗi service có database riêng, các service nói chuyện bằng REST/JSON.
- So sánh với cách làm một ứng dụng nguyên khối (monolith): được gì, mất gì.

## Đọc code

1. [`docker-compose.yml`](../../docker-compose.yml): danh sách mọi thành phần, cổng, database của từng service.
2. [`infra/postgres/init/01-create-databases.sql`](../../infra/postgres/init/01-create-databases.sql): 5 database trên một máy chủ PostgreSQL.
3. [`services/gateway/src/gateway/routes.py`](../../services/gateway/src/gateway/routes.py): bảng định tuyến, tiền tố nào đi tới service nào.

## 1. SOA là gì

**SOA (Service-Oriented Architecture, kiến trúc hướng dịch vụ)** chia một hệ thống lớn thành nhiều **service**. Mỗi service:

- lo **một nghiệp vụ** trọn vẹn (người dùng, lớp học, bài tập, học tập);
- tự giữ **dữ liệu của mình** và chỉ cho bên ngoài đụng tới dữ liệu đó qua **API** của nó;
- chạy thành **một tiến trình riêng**, build và triển khai riêng, có thể viết bằng ngôn ngữ khác nhau.

Các service hợp tác bằng cách **gọi API của nhau** qua mạng. Ứng dụng phía người dùng (web, mobile) không gọi thẳng từng service mà đi qua một **cửa vào chung** là API Gateway.

## 2. Bức tranh NamBeDe

```mermaid
flowchart LR
    web["Web (React)"] --> gw
    app["Android (Kotlin)"] --> gw
    gw["API Gateway / BFF<br/>FastAPI :8000"]
    gw --> auth["Auth Service<br/>Spring Boot :8081"]
    gw --> cls["Class Service<br/>Spring Boot :8082"]
    gw --> ex["Exercise Service<br/>Spring Boot :8083"]
    gw --> learn["Learning Service<br/>FastAPI :8084"]
    gw --> notif["Notification Service<br/>FastAPI :8085"]
    auth --> db1[("auth_db")]
    cls --> db2[("class_db")]
    ex --> db3[("exercise_db")]
    learn --> db4[("learning_db")]
    notif --> db5[("notification_db")]
    ex -. "lấy câu hỏi" .-> learn
    ex -. "thông tin lớp, kiểm tra thành viên" .-> cls
    learn -. "gói FREE / VIP, họ tên" .-> auth
    cls -. "lấy họ tên" .-> auth
    mq[("RabbitMQ")]
    ex == "exercise.assigned, exercise.submitted" ==> mq
    auth == "user.deleted" ==> mq
    mq ==> learn
    mq ==> cls
    mq ==> notif
```

Đường nét liền là request của client đi qua gateway; đường nét đứt là các service gọi nhau bằng REST; đường đậm là **sự kiện** qua RabbitMQ (bài 8 có bảng đầy đủ).

| Thành phần | Công nghệ | Cổng | Database | Lo việc gì |
|---|---|---|---|---|
| API Gateway (BFF) | Python, FastAPI | 8000 | không có | Cửa vào duy nhất: kiểm tra JWT, chuyển request tới đúng service, gộp dữ liệu cho dashboard |
| Auth Service | Java, Spring Boot | 8081 | `auth_db` | Tài khoản, đăng nhập, cấp JWT, vai trò, gói FREE / VIP |
| Class Service | Java, Spring Boot | 8082 | `class_db` | Lớp học, mã lớp, sinh viên trong lớp |
| Exercise Service | Java, Spring Boot | 8083 | `exercise_db` | Giao bài tập, bài làm, chấm điểm |
| Learning Service | Python, FastAPI | 8084 | `learning_db` | Chủ đề, ngân hàng câu hỏi, luyện tập, từ vựng, streak, điểm, xếp hạng |
| Notification Service | Python, FastAPI | 8085 | `notification_db` | Thông báo cho sinh viên (bài tập mới, bài sắp hết hạn); chỉ nhận sự kiện, không gọi service nào |
| RabbitMQ | RabbitMQ 4 | 5672, console 15672 | | Chuyển sự kiện giữa các service (`exercise.assigned`, `exercise.submitted`, `user.deleted`) |
| Web | React, Vite, nginx | 80 | | Giao diện cho cả 3 vai trò |
| Android | Kotlin, Jetpack Compose | | | Ứng dụng cho sinh viên |
| PostgreSQL | PostgreSQL 17 | 5432 | 5 database | Một máy chủ, mỗi service một database riêng |

Hai ngôn ngữ backend (Java và Python) được dùng **có chủ đích**: để thấy các service độc lập thật, chỉ cần thống nhất với nhau về HTTP, JSON và JWT.

## 3. Ba quy tắc của dự án

### Quy tắc 1: client chỉ gọi gateway

Web và Android chỉ biết một địa chỉ: `/api/...` của gateway. Gateway nhìn **tiền tố đường dẫn** để biết chuyển tới đâu, ví dụ `/api/classes/...` tới Class Service, `/api/practice/...` tới Learning Service.

Lợi ích:

- Client không cần biết có bao nhiêu service, chạy ở đâu. Tách hay gộp service sau này, client không phải sửa.
- Kiểm tra token, CORS, định dạng lỗi chung được làm **một lần** ở gateway.
- Gateway có thể **gộp dữ liệu** từ nhiều service cho một màn hình, gọi là **BFF** (Backend For Frontend). Màn Tổng quan của sinh viên chỉ gọi một API `GET /api/dashboard/student`, gateway tự hỏi cả 4 service (bài 7).

### Quy tắc 2: mỗi service có database riêng

Exercise Service cần biết sinh viên có trong lớp không, nhưng **không được đọc bảng `class_students`** của Class Service. Nó phải hỏi qua API: `GET /classes/{id}/students/{studentId}/exists`.

Vì sao chịu khó vậy?

- Class Service được tự do đổi cấu trúc bảng mà không làm hỏng service khác, miễn là giữ nguyên API.
- Mỗi service tự chịu trách nhiệm về đúng sai của dữ liệu mình giữ.
- Có thể tách database ra máy chủ khác, đổi công nghệ lưu trữ cho một service mà các service còn lại không biết.

Cái giá phải trả: không có khóa ngoại giữa các database (`student_id` trong `class_db` chỉ là một con số), không có transaction trải trên nhiều service. Bài 9 nói cách dự án xử lý.

### Quy tắc 3: nói chuyện bằng REST/JSON hoặc sự kiện, xác thực bằng JWT

- Lời gọi cần câu trả lời ngay, kể cả giữa các service, là HTTP với JSON. Việc chỉ cần **báo cho bên khác biết** (đã nộp bài, đã xóa người dùng) đi bằng sự kiện JSON qua RabbitMQ (bài 8).
- Người dùng đăng nhập ở Auth Service, nhận một **JWT**. Token đi kèm mọi request; gateway và **từng service** đều tự kiểm tra chữ ký bằng khóa công khai của Auth Service (RS256), không cần hỏi lại mỗi lần; chỉ Auth Service có khóa riêng để ký (bài 3).
- Khi một service gọi service khác thay cho người dùng, nó **chuyển tiếp chính token của người dùng**. Service được gọi nhờ vậy biết ai đang hỏi và áp đúng quyền.

## 4. Một ví dụ đi xuyên hệ thống

Giảng viên giao một bài tập gồm 3 câu hỏi cho lớp Tiếng Anh 10A1:

```mermaid
sequenceDiagram
    participant W as Web
    participant G as Gateway
    participant E as Exercise Service
    participant L as Learning Service
    W->>G: POST /api/exercises (JWT giảng viên)
    G->>G: kiểm tra JWT
    G->>E: POST /exercises (chuyển tiếp JWT)
    E->>E: kiểm tra JWT, đúng là giảng viên của lớp?
    loop mỗi câu hỏi
        E->>L: GET /questions/{id} (JWT giảng viên)
        L-->>E: nội dung câu hỏi
    end
    E->>E: lưu bài tập và bản sao các câu hỏi vào exercise_db
    E-->>G: 201 bài tập
    G-->>W: 201 bài tập
```

Điểm đáng chú ý: Exercise Service **chép** nội dung câu hỏi vào database của mình. Sau này giảng viên sửa hay xóa câu trong ngân hàng, bài đã giao và điểm đã chấm vẫn giữ nguyên (bài 5).

## 5. So với ứng dụng nguyên khối

| | Nguyên khối (monolith) | SOA như NamBeDe |
|---|---|---|
| Triển khai | Một ứng dụng, một lần deploy | 6 tiến trình (gateway và 5 service), cộng RabbitMQ; deploy riêng từng cái được |
| Dữ liệu | Một database, join thoải mái | Mỗi service một database, muốn ghép phải gọi API |
| Khi một phần lỗi | Cả ứng dụng có thể sập | Phần khác vẫn chạy; màn nào cần service lỗi thì báo lỗi riêng màn đó |
| Công nghệ | Một ngôn ngữ, một framework | Mỗi service chọn công nghệ hợp nhất |
| Độ phức tạp | Đơn giản hơn nhiều khi hệ thống nhỏ | Phải lo mạng, timeout, xác thực giữa service, dữ liệu phân tán |
| Hợp với | Nhóm nhỏ, sản phẩm mới | Hệ thống lớn, nhiều nhóm cùng làm, cần mở rộng từng phần |

SOA không "tốt hơn" một cách tuyệt đối. NamBeDe chọn SOA vì mục đích **học**: thấy rõ ranh giới service, lời gọi qua mạng và cách xử lý khi một phần hỏng.

**SOA và microservices**: microservices là một kiểu SOA với service nhỏ hơn, mỗi service thường do một nhóm sở hữu, hay dùng thêm hàng đợi tin nhắn. NamBeDe giữ ở mức vừa phải: 5 service theo nghiệp vụ, gọi nhau đồng bộ bằng REST khi cần câu trả lời, và từ Phase 10 phát sự kiện qua một hàng đợi tin nhắn (RabbitMQ) khi chỉ cần báo cho nhau biết.

## Thực hành

1. Mở `docker-compose.yml`. Mỗi service lấy địa chỉ database từ biến môi trường nào? Gateway lấy địa chỉ 5 service từ biến nào?
2. Chạy `docker compose ps`. Đối chiếu với bảng ở mục 2: tên container, cổng, trạng thái healthy.
3. Thử gọi thẳng một service, bỏ qua gateway: `curl -i http://localhost:8082/classes`. Kết quả là gì, vì sao? Gọi qua gateway `curl -i http://localhost:8000/api/classes` thì sao?
4. Mở [`routes.py`](../../services/gateway/src/gateway/routes.py): `/api/auth` có cần token ở gateway không? Vì sao phải như vậy?

## Câu hỏi ôn tập

1. Kể tên 5 service và database của từng service. Thành phần nào không có database?
2. Exercise Service muốn biết họ tên sinh viên thì phải làm gì? Vì sao không join bảng `users`?
3. Nêu hai lợi ích và hai cái giá của việc tách database theo service.
4. BFF khác API Gateway thuần ở điểm nào? Tìm một API của NamBeDe là BFF.
