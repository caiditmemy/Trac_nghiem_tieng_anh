# Bài tập lớn

Các bài xếp từ dễ đến khó. Mỗi bài ghi rõ mục tiêu, nên đọc file nào, và **tiêu chí hoàn thành** để tự chấm. Một số bài là **điểm yếu có thật** của dự án, tìm thấy khi đọc kỹ code: sửa chúng là luyện đúng việc của người làm phần mềm.

Bài có dấu **✅** đã được làm trong dự án (Phase 9 trở đi), nên đề bài mô tả code **trước** khi sửa. Muốn tự làm thì bắt đầu từ bản trước Phase 9: `git switch -c bai-tap/<tên-bài> 2ad16da`. Làm xong, so với lời giải mẫu: `git log --oneline --grep "<từ khóa>"` rồi `git show <mã commit>`; từ khóa ghi ở từng bài.

## Cách làm một bài

1. Tạo nhánh: `git switch -c bai-tap/<tên-bài>`.
2. Đọc các file gợi ý, vẽ ra những service bị ảnh hưởng và những lời gọi thay đổi trước khi viết code.
3. Viết code **kèm test**. Chạy test của thành phần đã sửa (bài 12).
4. Build lại thành phần đó: `docker compose up -d --build <service>`; thử bằng Swagger (bài 2).
5. Chạy `make status`, và `make smoke` nếu có sửa app hay API mà app dùng.
6. Cập nhật tài liệu: README của service, `docs/API.md` nếu API đổi.

## Mức 1: làm quen

### 1.1 Phòng học của lớp

Thêm trường `room` (phòng học, tối đa 50 ký tự, không bắt buộc) cho lớp.

- Đọc: `class-service/.../db/migration/`, `Classroom.java`, `dto/ClassRequest.java`, `dto/ClassResponse.java`, `ClassService.java`; web: `components/ClassFormDialog.tsx`.
- Gợi ý: thêm migration **`V2__class_room.sql`**, không sửa `V1`.
- Hoàn thành khi: tạo, sửa lớp có phòng học; `GET /api/classes` trả `room`; test controller kiểm tra phòng học dài quá 50 ký tự bị 400; web hiện phòng học trong chi tiết lớp.

### 1.2 Độ khó của câu hỏi

Thêm `difficulty` (`EASY`, `MEDIUM`, `HARD`, mặc định `MEDIUM`) cho câu hỏi, lọc được `GET /questions?difficulty=HARD`.

- Đọc: `learning-service/.../models.py`, `schemas.py`, `routers/questions.py`, `alembic/versions/`.
- Gợi ý: tạo migration bằng `uv run alembic revision --autogenerate -m "question difficulty"`, đọc lại file sinh ra, chạy `uv run alembic check`.
- Hoàn thành khi: test mới cho bộ lọc qua; câu cũ có `MEDIUM`; Swagger hiện tham số mới.

### 1.3 Email trên màn Tổng quan của app

Hiện email của sinh viên dưới lời chào.

- Đọc: `android/.../ui/home/Home.kt`, `ui/ScreenshotTest.kt`.
- Hoàn thành khi: `verifyPaparazziDebug` qua sau khi đã `recordPaparazziDebug` lại ảnh; `make smoke` đạt.

## Mức 2: sửa lỗi thật, thêm quy tắc

### 2.1 Mật khẩu dài hơn 72 byte (lỗi thật) ✅

Lời giải mẫu: từ khóa `72 bytes`. Ràng buộc mới `@MaxBytes` ở `auth-service/.../common/MaxBytes.java`.

`RegisterRequest`, `CreateUserRequest`, `ChangePasswordRequest` giới hạn mật khẩu 72 **ký tự**, nhưng bcrypt chỉ nhận tối đa 72 **byte**. Một mật khẩu tiếng Việt có dấu chưa tới 72 ký tự vẫn có thể dài hơn 72 byte (mỗi chữ có dấu chiếm 2 đến 3 byte), khi đó Auth Service ném lỗi và trả **500**.

- Đọc: `auth-service/.../auth/dto/RegisterRequest.java`, `user/dto/*Request.java`, `user/UserService.java`, `common/GlobalExceptionHandler.java`.
- Hoàn thành khi: test tái hiện được lỗi (ví dụ mật khẩu 40 chữ "ệ") trước khi sửa; sau khi sửa trả **400** với thông báo rõ ràng; đăng ký, tạo người dùng, đổi mật khẩu đều được kiểm tra.

### 2.2 Giới hạn sĩ số lớp

Giảng viên đặt `maxStudents` cho lớp; lớp đủ người thì tham gia bị 409 "Class is full".

- Đọc: `ClassService.join`, `ClassMemberRepository`.
- Suy nghĩ: hai sinh viên tham gia cùng lúc vào chỗ trống cuối cùng thì sao? Kiểm tra trong code có đủ không, hay cần khóa ở database?
- Hoàn thành khi: test cho lớp đầy; web hiện "đã đủ sĩ số"; trả lời được câu hỏi về hai request đồng thời.

### 2.3 Gateway giữ tên file tải về (lỗi thật) ✅

Lời giải mẫu: từ khóa `Content-Disposition`.

Gateway chỉ trả lại body, mã trạng thái và `Content-Type`; header `Content-Disposition` của file Excel mẫu bị mất, client không biết tên file (bài 7).

- Đọc: `gateway/src/gateway/proxy.py`, `tests/test_gateway.py`.
- Hoàn thành khi: chọn một danh sách header được phép trả về (ít nhất `Content-Disposition`), có test bằng respx; tải file mẫu qua `curl -OJ` ra đúng tên `mau-cau-hoi.xlsx`.

### 2.4 Token trong bản sao lưu của Android (lỗi thật) ✅

Lời giải mẫu: từ khóa `backups`. Dự án chọn loại file `nambede.session` khỏi sao lưu thay vì tắt sao lưu, vì từ Android 12 `allowBackup="false"` không chặn việc chuyển dữ liệu sang máy mới.

`AndroidManifest.xml` để `allowBackup="true"` và các file luật sao lưu đang trống, nên SharedPreferences chứa JWT có thể nằm trong bản sao lưu của máy.

- Đọc: `android/app/src/main/AndroidManifest.xml`, `res/xml/backup_rules.xml`, `res/xml/data_extraction_rules.xml`, `data/SessionStore.kt`.
- Hoàn thành khi: loại `nambede.session` khỏi sao lưu (hoặc tắt sao lưu, có giải thích lựa chọn); build release vẫn chạy; `make smoke` đạt.

### 2.5 Test cho web ✅

Lời giải mẫu: từ khóa `Vitest`.

Web chưa có unit test (bài 10).

- Gợi ý: Vitest và Testing Library. Bắt đầu với `errorText` trong `lib/api.ts` và `RequireAuth` (chưa đăng nhập thì chuyển về `/login`, sai vai trò thì về `/dashboard`).
- Hoàn thành khi: `npm test` chạy được; thêm bước test vào job `web` trong `.gitlab-ci.yml`.

## Mức 3: thiết kế

### 3.1 Không mất điểm khi Learning Service tắt ✅

Lời giải mẫu: từ khóa `outbox`. Dự án dùng outbox **cùng với** RabbitMQ (bài 8, mục 7), nên điểm cũng không mất khi chính RabbitMQ tắt; Learning Service không còn gọi ngược Exercise Service.

Hiện tại Learning Service tắt đúng lúc sinh viên nộp bài thì bài đó mất điểm hoạt động (bài 5, bài 8).

- Gợi ý: mẫu **outbox**. Trong cùng transaction nộp bài, ghi một dòng "cần báo điểm cho bài 50" vào bảng mới của `exercise_db`; một tác vụ chạy định kỳ (`@Scheduled`) gửi các dòng chưa gửi và đánh dấu đã gửi khi thành công. Thử lại an toàn vì `POST /activities/exercise` idempotent.
- Hoàn thành khi: tắt Learning, nộp bài, bật lại Learning: trong vòng một phút điểm được cộng, và chỉ cộng một lần; có test cho tác vụ gửi.

### 3.2 Khóa tài khoản có hiệu lực ngay ✅

Lời giải mẫu: từ khóa `RS256` (cách `tokenVersion`, gateway hỏi `GET /auth/session` và giữ câu trả lời 10 giây; bài 3, mục 6 có bảng so sánh ba cách). Bài mở rộng: đổi mật khẩu hiện chưa kết thúc các phiên khác; làm sao kết thúc chúng mà người vừa đổi không bị đăng xuất?

Hiện tại khóa tài khoản không chặn được token đang có (bài 3).

- Phân tích ít nhất hai cách: token sống ngắn kèm refresh token; thêm `tokenVersion` vào bảng `users` và vào JWT, tăng lên khi khóa hay đổi vai trò, nơi kiểm tra so với giá trị hiện tại; danh sách token bị thu hồi.
- Mỗi cách: chỗ nào phải sửa, thêm bao nhiêu lời gọi tới Auth Service mỗi request, điều gì xảy ra khi Auth Service tắt.
- Hoàn thành khi: có một trang viết so sánh, và hiện thực một cách kèm test.

### 3.3 Dọn dữ liệu khi xóa người dùng ✅

Lời giải mẫu: từ khóa `user.deleted`. Exercise Service chọn giữ bài làm cho bảng điểm (bài 9).

Xóa người dùng ở Auth Service để lại dữ liệu mồ côi ở các service khác (bài 9).

- Thiết kế: ai báo, báo cho ai, mỗi service xử lý thế nào (xóa khỏi lớp? giữ bài làm cho bảng điểm? ẩn khỏi bảng xếp hạng?). Viết ra trước khi code.
- Hoàn thành khi: xóa một sinh viên rồi không còn dòng mồ côi nào ở `class_db`, bảng xếp hạng không hiện người đó; có test.

### 3.4 Thêm một service mới: Notification Service ✅

Lời giải mẫu: từ khóa `Notification`. Dự án làm thêm nhắc hạn nộp và tự tạo database cho volume cũ. Bài mở rộng: sinh viên vào lớp **sau** khi bài được giao hiện không nhận thông báo; thêm sự kiện `class.joined` để sửa điều đó.

Sinh viên nhận thông báo khi có bài tập mới hoặc sắp hết hạn.

- Gợi ý: service FastAPI mới (theo mẫu Learning Service) với database `notification_db`; Exercise Service báo sang khi giao bài (giống cách báo điểm); API `GET /api/notifications` cho sinh viên.
- Phải sửa: `infra/postgres/init` (database mới; nhớ là chỉ chạy trên volume trống), `docker-compose.yml`, bảng định tuyến của gateway, `SPECS` trong `docs.py` để hiện trên Swagger, `FIXED_PORTS` trong `deploy.py`, `.gitlab-ci.yml`.
- Hoàn thành khi: `make deploy` dựng được service mới, `make status` hiện nó healthy, Swagger chung có mục mới, web có biểu tượng thông báo.

### 3.5 Xuất bảng điểm ra Excel

`GET /api/exercises/{id}/results.xlsx` trả file Excel bảng điểm cho giảng viên.

- Suy nghĩ: làm ở Exercise Service (Java, thư viện Apache POI) hay để web tự tạo file từ JSON? Viết ra lý do chọn.
- Hoàn thành khi: tải được file từ trang kết quả; nhớ bài 2.3 về header tên file.

## Gợi ý chấm điểm

| Tiêu chí | Tỉ trọng |
|---|---|
| Chạy đúng theo tiêu chí hoàn thành | 40% |
| Test: có test mới, test cũ vẫn qua, CI xanh | 25% |
| Đúng kiến trúc: không đọc database của service khác, quyền kiểm tra ở service, lỗi theo dạng chung | 20% |
| Tài liệu: README, `docs/API.md`, giải thích lựa chọn thiết kế | 15% |
