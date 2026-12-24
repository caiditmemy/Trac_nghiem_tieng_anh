# Bài 8. Giao tiếp giữa các service

## Mục tiêu

- Liệt kê được mọi lời gọi giữa các service trong NamBeDe: ai gọi ai, để làm gì.
- Biết ba cách phản ứng khi service kia không trả lời và chọn cách hợp với từng tình huống.
- Hiểu vì sao lời gọi nào cũng phải có timeout.
- Hiểu khi nào gọi trực tiếp (REST, đồng bộ), khi nào phát sự kiện (RabbitMQ, bất đồng bộ), và các khái niệm đi kèm: outbox, idempotency, dead-letter queue.

## Đọc code

- `services/class-service/.../auth/AuthClient.java`
- `services/exercise-service/.../clients/RemoteServices.java`, `ClassClient.java`, `LearningClient.java`
- `services/learning-service/src/learning_service/auth_client.py`, `events.py`
- `services/exercise-service/.../events/`, `services/auth-service/.../events/` (phát sự kiện), `services/class-service/.../events/` (nhận sự kiện)
- `services/gateway/src/gateway/proxy.py`, `dashboard.py`

## 1. Gọi đồng bộ bằng REST, chuyển tiếp token

Phần lớn lời gọi giữa các service là HTTP đồng bộ (từ Phase 10 có thêm **sự kiện** bất đồng bộ, mục 7): service A gửi request rồi **chờ** service B trả lời mới làm tiếp. Địa chỉ của nhau lấy từ biến môi trường; trong Docker là **tên service** (`http://class-service:8082`), vì Docker Compose cho các container trong cùng mạng gọi nhau bằng tên.

Mỗi lời gọi mang theo **token của người dùng đang thao tác** (bài 3). Không có tài khoản hệ thống nào được quyền vượt mức.

## 2. Bản đồ các lời gọi

```mermaid
flowchart LR
    gw["Gateway"] --> auth["Auth"]
    gw --> cls["Class"]
    gw --> ex["Exercise"]
    gw --> learn["Learning"]
    cls -- "/users/lookup" --> auth
    ex -- "/classes, /classes/{id}, .../students, .../exists" --> cls
    ex -- "/questions/{id}" --> learn
    learn -- "/users/{id}/account-type, /users/lookup" --> auth
    mq[("RabbitMQ")]
    ex -. "exercise.submitted" .-> mq
    auth -. "user.deleted" .-> mq
    mq -. "exercise.submitted, user.deleted" .-> learn
    mq -. "user.deleted" .-> cls
    notif["Notification"]
    mq -. "exercise.assigned, exercise.submitted, user.deleted" .-> notif
```

Đường nét liền là lời gọi REST; đường nét đứt là sự kiện qua RabbitMQ (mục 7).

| Gọi từ | Tới | API | Để làm gì | Bên được gọi không trả lời thì |
|---|---|---|---|---|
| Gateway | cả 4 | mọi `/api/...` | Chuyển tiếp request của client | **502** |
| Gateway (dashboard) | Auth | `GET /users/me` | Thông tin sinh viên | **502** cả dashboard |
| Gateway | Auth | `GET /auth/session` | Phiên đăng nhập còn mở không (bài 3, mục 6); giữ câu trả lời 10 giây mỗi người dùng | cho qua theo chữ ký, ghi cảnh báo |
| Gateway và 4 service | Auth | `GET /.well-known/jwks.json` | Khóa công khai để kiểm tra token; đọc một lần, đọc lại khi gặp `kid` mới | dùng khóa đã có; chưa có khóa nào thì **502** |
| Gateway (dashboard) | Class, Exercise, Learning | `GET /classes`, `GET /exercises`, `GET /streak`, `GET /ranking/weekly?limit=0` | Các con số trên Tổng quan | ô đó `null` |
| Class | Auth | `GET /users/lookup?ids=` | Họ tên giảng viên, sinh viên | vẫn trả dữ liệu, họ tên `null` |
| Exercise | Class | `GET /classes`, `GET /classes/{id}`, `GET /classes/{id}/students` | Lớp được xem, ai là giảng viên của lớp, bảng điểm | **502** |
| Exercise | Class | `GET /classes/{id}/students/{sid}/exists` | Sinh viên có trong lớp không, khi mở bài | **502** |
| Exercise | Learning | `GET /questions/{id}` | Chép câu hỏi khi giao bài | **502** |
| Learning | Auth | `GET /users/{id}/account-type` | Giới hạn luyện tập FREE / VIP | tạm tính **FREE** |
| Learning | Auth | `GET /users/lookup?ids=` | Họ tên tác giả câu hỏi, bảng xếp hạng | họ tên `null` |

Trước Phase 10 có một cặp **Exercise → Learning → Exercise**: Exercise báo điểm bằng `POST /activities/exercise`, rồi Learning quay lại đọc bài làm bằng `GET /submissions/{id}`. Phụ thuộc hai chiều như vậy làm hai service khó tách rời. Từ Phase 10, Exercise phát sự kiện `exercise.submitted` **mang đủ dữ liệu**, nên Learning không phải hỏi lại; giữa hai service chỉ còn một chiều REST (Exercise lấy câu hỏi từ Learning).

## 3. Ba cách phản ứng khi bên kia không trả lời

| Cách | Dùng khi | Ví dụ trong dự án |
|---|---|---|
| **Báo lỗi** (502) | Thiếu dữ liệu đó thì không làm tiếp được hoặc làm sai | Giao bài cần câu hỏi; mở bài cần biết sinh viên có trong lớp; dashboard cần biết người dùng là ai |
| **Xuống cấp** (dùng giá trị thay thế) | Dữ liệu là phần phụ, có giá trị thay thế an toàn | Họ tên `null`; ô dashboard `null`; gói tài khoản tạm tính FREE |
| **Phát sự kiện, xử lý sau** | Bên kia không cần trả lời ngay, nhưng việc đó không được mất | Báo điểm hoạt động sau khi nộp bài; dọn dữ liệu khi xóa người dùng (mục 7) |

Câu hỏi để chọn: *"Nếu thiếu dữ liệu này, người dùng có bị thiệt hay bị lừa không?"* Thiếu họ tên thì không sao. Tính nhầm VIP cho người FREE là cho không quyền lợi, nên tạm tính FREE (chặt hơn) chứ không tính VIP. Thiếu danh sách thành viên mà vẫn cho mở bài là để người ngoài lớp làm bài, nên phải báo lỗi.

## 4. Timeout ở mọi lời gọi

| Lời gọi | Timeout |
|---|---|
| Gateway → service | 15 giây (`REQUEST_TIMEOUT_SECONDS`) |
| Class, Exercise → service khác (Java `RestClient`) | 2 giây để kết nối, 5 giây để chờ trả lời |
| Learning → Auth (`httpx`) | 5 giây |

Không có timeout, một service **treo** (chưa chết hẳn, nhận kết nối nhưng không trả lời) sẽ giữ luồng của service gọi nó mãi; các request khác dồn lại, rồi chính service gọi cũng treo theo, lan ngược lên gateway. Hiện tượng này gọi là **lỗi dây chuyền** (cascading failure). Timeout cắt dây chuyền đó: chờ đủ lâu thì bỏ, trả lỗi hoặc giá trị thay thế.

Service bị tắt hẳn thì lỗi đến ngay (từ chối kết nối); service bị treo thì phải chờ hết timeout. Thực hành 2 cho thấy sự khác nhau.

## 5. Docker Compose và thứ tự khởi động

```yaml
gateway:
  depends_on:
    auth-service: { condition: service_started }
    ...
class-service:
  depends_on:
    postgres: { condition: service_healthy }
```

- Các service chờ PostgreSQL **healthy** mới khởi động, vì thiếu database thì migration không chạy được.
- Gateway chỉ chờ các service **khởi động** (`service_started`), không chờ healthy: gateway phải sống được khi một service đang tắt, để còn trả 502 (chú thích trong `docker-compose.yml`).
- Nginx của web tìm địa chỉ gateway mỗi lần có request (`resolver 127.0.0.11`), nên web vẫn mở được khi gateway đang khởi động lại.

## 6. Gọi trực tiếp hay phát sự kiện

| | Gọi trực tiếp (REST) | Phát sự kiện (RabbitMQ) |
|---|---|---|
| Bên gọi chờ trả lời | Có | Không: gửi xong là làm tiếp |
| Bên kia đang tắt | Lỗi ngay (502) hoặc phải xuống cấp | Sự kiện nằm chờ, bên kia bật lại thì xử lý |
| Kết quả | Có ngay | Có sau vài giây (**nhất quán sau**, eventual consistency) |
| Bên gửi biết ai nhận | Có, gọi đúng địa chỉ | Không: ai cần thì tự đăng ký nghe |
| Dùng khi | Cần câu trả lời để làm tiếp: sinh viên có trong lớp không, nội dung câu hỏi, gói FREE / VIP | Báo một việc **đã xảy ra** cho ai quan tâm: đã nộp bài, đã xóa người dùng |

Câu hỏi để chọn: *"Bên gọi có cần câu trả lời để làm tiếp không?"* Mở bài cần biết sinh viên có trong lớp, nên phải gọi trực tiếp. Nộp bài thì không cần chờ Learning Service cộng điểm xong, nên phát sự kiện là hợp.

**Thử lại** (retry) chỉ an toàn khi việc đó **idempotent**, tức làm hai lần cũng như làm một lần. Cộng điểm có khóa `EXERCISE:<id>`, nên nhận một sự kiện hai lần vẫn chỉ cộng một lần; một API "cộng 20 điểm" không có khóa như vậy mà thử lại thì sẽ cộng trùng.

## 7. Sự kiện qua RabbitMQ

| Sự kiện | Ai phát | Dữ liệu (`data`) | Ai nhận, làm gì |
|---|---|---|---|
| `exercise.assigned` | Exercise Service, khi giảng viên giao bài | `exerciseId`, `title`, `classId`, `className`, `teacherId`, `dueAt`, `studentIds` | Notification Service: thông báo "Bài tập mới" cho từng sinh viên, ghi hạn nộp để nhắc |
| `exercise.submitted` | Exercise Service, khi sinh viên nộp bài | `submissionId`, `exerciseId`, `exerciseTitle`, `classId`, `studentId`, `correctCount`, `questionCount`, `score`, `submittedAt` | Learning Service: +20 điểm, +1 mỗi câu đúng, một ngày học vào streak. Notification Service: thôi nhắc bài đó |
| `user.deleted` | Auth Service, khi admin xóa người dùng | `userId`, `role` | Class Service: sinh viên rời mọi lớp. Learning Service: xóa lượt luyện tập, từ vựng, streak, điểm. Notification Service: xóa thông báo |

Mỗi message là JSON `{"id", "type", "occurredAt", "requestId", "data"}`; `requestId` là mã của request đã gây ra sự kiện (bài 7, mục 7). Thiết lập trên RabbitMQ:

- Một **exchange** kiểu topic `nambede.events`. Bên gửi chỉ gửi tới exchange kèm **routing key** là tên sự kiện; bên gửi không biết có những ai nhận.
- Mỗi service nhận có **queue riêng**, gắn (bind) với những routing key nó quan tâm: `learning-service.events` nhận `exercise.submitted` và `user.deleted`; `class-service.user-deleted` nhận `user.deleted`; `notification-service.events` nhận cả ba. Một sự kiện gửi một lần, mỗi queue nhận một bản: thêm Notification Service không phải sửa dòng nào ở bên gửi `exercise.submitted`.
- Queue lưu trên đĩa (quorum queue). Service nhận đang tắt thì message nằm chờ trong queue.
- **Dead-letter queue**: một sự kiện xử lý lỗi mãi (dữ liệu hỏng, lỗi code) được chuyển sang queue `nambede.dead-letter` để người vận hành xem, thay vì làm tắc cả queue. Class Service thử 3 lần (cách nhau 1 giây, rồi 2 giây) rồi từ chối; Learning Service trả message về queue và RabbitMQ chuyển nó đi sau 5 lần giao; message không phải sự kiện thì bị chuyển ngay.
- Mỗi service tự khai báo exchange và queue khi khởi động; khai báo lại không sao, nên service nào chạy trước cũng được.

**Bên gửi dùng outbox** (bài 5, mục 4): sự kiện được ghi vào bảng `outbox_events` trong cùng transaction với thay đổi dữ liệu, rồi một tác vụ nền gửi lên RabbitMQ và chờ xác nhận. RabbitMQ tắt thì sự kiện chờ trong bảng.

**Bên nhận chịu được trùng**: outbox giao **ít nhất một lần**, nên một sự kiện có thể đến hai lần. Cộng điểm có khóa theo bài làm; xóa dữ liệu đã xóa rồi thì không còn gì để xóa.

**Không mất gì khi một phần tắt**:

| Đang tắt | Nộp bài | Điểm hoạt động |
|---|---|---|
| Learning Service | Thành công | Sự kiện chờ trong queue `learning-service.events`; bật lại là được cộng |
| RabbitMQ | Thành công | Sự kiện chờ trong bảng `outbox_events`; bật lại RabbitMQ thì được gửi, rồi được cộng |
| Notification Service | Thành công (giao bài cũng vậy) | Không liên quan; thông báo "Bài tập mới" chờ trong queue `notification-service.events` |

**Một service chỉ sống bằng sự kiện**: Notification Service không gọi service nào. Muốn biết lớp có những ai, nó không hỏi Class Service (xử lý sự kiện thì không có token người dùng nào để hỏi), mà Exercise Service đưa sẵn danh sách `studentIds` vào `exercise.assigned`. Muốn nhắc hạn nộp, nó giữ **bản sao** hạn nộp trong bảng `deadlines` của mình, rồi một tác vụ nền mỗi phút tìm bài còn dưới 24 giờ mà sinh viên chưa nộp. Cái giá: sinh viên vào lớp **sau** khi bài được giao thì không nhận thông báo cho bài đó, vì danh sách đã chốt lúc giao.

Ứng dụng xử lý sự kiện cũng phải tự **kết nối lại**. Một lỗi thật đã gặp khi làm Phase 10: lúc container RabbitMQ dừng, tên `rabbitmq` không phân giải được, thư viện `pika` ném `socket.gaierror` (không phải lỗi AMQP) và luồng nhận sự kiện của Learning Service chết. Sự kiện vẫn nằm an toàn trong queue, nhưng không ai nhận nữa cho tới khi khởi động lại service. Bài học: vòng lặp kết nối lại phải bắt mọi lỗi, và phải thử tắt thật từng thành phần (`scripts/system_test.py`, thực hành 5).

## Thực hành

Điền bảng sau, mỗi dòng tắt một service (`docker compose stop <service>`), thử, rồi bật lại (`docker compose start <service>`):

| Service tắt | Web giảng viên: Lớp học | Web sinh viên: Tổng quan | Giao bài | Sinh viên mở bài | Nộp bài | Luyện tập |
|---|---|---|---|---|---|---|
| auth-service | | | | | | |
| class-service | | | | | | |
| exercise-service | | | | | | |
| learning-service | | | | | | |

1. Đối chiếu bảng vừa điền với bảng ở mục 2. Có ô nào khác dự đoán không?
2. **Treo khác tắt**: `docker compose pause learning-service` (container bị đóng băng, không trả lời). Cho giảng viên giao bài và đo thời gian tới khi có lỗi. So với khi `stop`. Xong thì `docker compose unpause learning-service`.
3. Trong lúc Learning Service bị pause, gọi `GET /api/dashboard/student`. Mất bao lâu, ô nào `null`? Giải thích bằng bảng timeout ở mục 4.
4. Vẽ sơ đồ tuần tự cho thao tác "sinh viên mở một bài tập lần đầu", ghi rõ các lời gọi giữa service và token đi kèm.
5. **Sự kiện**: mở http://localhost:15672 (nambede / nambede), tab Queues. Tắt Learning Service, cho một sinh viên nộp bài: queue nào có thêm message? Bật lại: message biến mất sau bao lâu, điểm có được cộng không? Làm lại với `docker compose stop rabbitmq` và xem bảng `outbox_events` (bài 5, thực hành 6).
6. **Dead-letter**: trong console, mở exchange `nambede.events`, gửi (Publish message) một message với routing key `user.deleted` và nội dung `hello`. Message đó đi đâu? Vì sao Learning Service không thử lại nó 5 lần?

## Câu hỏi ôn tập

1. Vì sao Learning Service tạm tính FREE chứ không phải VIP khi Auth Service không trả lời?
2. Service tắt và service treo khác nhau thế nào với bên gọi? Timeout giải quyết trường hợp nào?
3. Vì sao gateway `depends_on` các service với `service_started` chứ không phải `service_healthy`?
4. Thử lại một lời gọi thì cần điều kiện gì để không gây sai dữ liệu?
5. NamBeDe đã thay lời gọi báo điểm bằng sự kiện qua RabbitMQ: được gì, mất gì?
6. Vì sao kiểm tra sinh viên có trong lớp vẫn là lời gọi trực tiếp mà không chuyển sang sự kiện?
