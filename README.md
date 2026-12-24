# NamBeDe

Ứng dụng học tập theo kiến trúc **SOA (Service-Oriented Architecture)**: sinh viên luyện tập, làm bài tập giảng viên giao, ôn từ vựng và theo dõi tiến độ. Hệ thống dùng đồng thời **FastAPI** và **Spring Boot**, mỗi service có database riêng, Web và Android chỉ giao tiếp qua một API Gateway.

Tài liệu đầy đủ: [hướng dẫn cài đặt, demo và kiểm thử](docs/HUONG-DAN.md), [danh sách API](docs/API.md), [giáo trình học SOA qua dự án](docs/giao-trinh/README.md). Thử mọi API ngay trên trình duyệt: Swagger chung ở http://localhost:8000/docs.

## Kiến trúc

```text
          Web (React)                Android
   http://nambede.dev.localhost         │
               │                        │
               └──────────┬─────────────┘
                          ▼
                ┌───────────────────┐
                │  FastAPI Gateway  │  :8000  kiểm tra JWT, định tuyến, gộp dữ liệu (BFF), X-Request-ID
                └─────────┬─────────┘
      ┌──────────────┬────┴─────────┬──────────────────┬────────────────────┐
      ▼              ▼              ▼                  ▼                    ▼
 Auth Service   Class Service   Exercise Service   Learning Service   Notification Service
 Spring Boot    Spring Boot     Spring Boot        FastAPI            FastAPI
   :8081          :8082           :8083              :8084              :8085
      │              │              │                  │                    │
   auth_db        class_db       exercise_db        learning_db       notification_db
      └──────────────┴──────────────┴─ PostgreSQL 17 ──┴────────────────────┘

 Sự kiện (bất đồng bộ), qua RabbitMQ :5672 (console :15672):
   Exercise ── exercise.assigned ───▶ Notification
   Exercise ── exercise.submitted ──▶ Learning, Notification
   Auth ────── user.deleted ────────▶ Class, Learning, Notification
```

| Thành phần | Công nghệ | Cổng | Database | Thư mục | Trách nhiệm |
|---|---|---|---|---|---|
| Web | React 19 + Vite, nginx | 80 | | `web` | Giao diện web |
| Gateway / BFF | FastAPI | 8000 | | `services/gateway` | Điểm vào duy nhất, kiểm tra JWT, định tuyến, gộp dữ liệu |
| Auth Service | Spring Boot 4 | 8081 | `auth_db` | `services/auth-service` | Người dùng, đăng nhập, JWT, vai trò, trạng thái, FREE/VIP |
| Class Service | Spring Boot 4 | 8082 | `class_db` | `services/class-service` | Lớp học, mã lớp, tham gia lớp |
| Exercise Service | Spring Boot 4 | 8083 | `exercise_db` | `services/exercise-service` | Bài tập, bản sao câu hỏi, bài làm, chấm điểm |
| Learning Service | FastAPI | 8084 | `learning_db` | `services/learning-service` | Chủ đề, ngân hàng câu hỏi, luyện tập, từ vựng, streak, xếp hạng |
| Notification Service | FastAPI | 8085 | `notification_db` | `services/notification-service` | Thông báo cho sinh viên: bài tập mới, bài sắp hết hạn; chỉ nhận sự kiện, không gọi service nào |
| RabbitMQ | RabbitMQ 4 | 5672, 15672 | | | Chuyển sự kiện giữa các service; console ở http://localhost:15672 (`nambede` / `nambede`) |
| Android | Kotlin + Jetpack Compose | | | `android` | Ứng dụng cho sinh viên, gọi cùng gateway và JWT như web |

Nguyên tắc:

- Client chỉ gọi gateway. Gateway chuyển `/api/<tiền tố>/...` tới service phụ trách.
- Mỗi service chỉ đọc database của chính nó. Cần dữ liệu của service khác thì gọi REST API của service đó.
- JWT ký **RS256** chỉ ở Auth Service (khóa riêng tự tạo lần đầu, lưu trong `auth_db`); gateway và từng service kiểm tra bằng khóa công khai ở `GET /.well-known/jwks.json`, nên không service nào khác tự tạo được token. Gateway còn hỏi Auth Service phiên đăng nhập còn mở không (`GET /auth/session`, lưu đệm 10 giây): admin khóa tài khoản hay đổi vai trò thì token cũ hết dùng được trong vòng 10 giây.
- Lỗi có chung dạng `{"status", "error", "message", "path"}`. Gateway trả **502** khi một service không truy cập được, các service khác vẫn chạy bình thường.
- Sinh viên tự đăng ký. Giảng viên và admin do admin tạo, không có đăng ký admin công khai.
- Service gọi service qua REST, kể cả giữa hai công nghệ: Class Service (Spring Boot) và Learning Service (FastAPI) đều gọi Auth Service (`GET /users/lookup`) để lấy họ tên. Nếu Auth Service lỗi, dữ liệu vẫn trả về, chỉ thiếu họ tên.
- Exercise Service (Spring Boot) hỏi Class Service xem sinh viên có trong lớp không trước khi cho làm bài, và lấy câu hỏi từ Learning Service (FastAPI) để sao chép khi giao bài.
- Learning Service hỏi Auth Service gói FREE / VIP trước mỗi lượt luyện tập (FREE tối đa 20 câu, VIP 50 câu).
- Việc chỉ cần báo cho service khác biết thì đi bằng **sự kiện** qua RabbitMQ thay vì gọi REST. Sinh viên nộp bài: Exercise Service phát `exercise.submitted`, Learning Service cộng điểm hoạt động. Admin xóa người dùng: Auth Service phát `user.deleted`, Class Service và Learning Service dọn dữ liệu của người đó. Sự kiện được ghi vào bảng outbox trong cùng transaction rồi mới gửi đi, nên RabbitMQ hay bên nhận đang tắt cũng không mất sự kiện.
- Khi giảng viên giao bài, Exercise Service lưu **bản sao nội dung câu hỏi** (bảng `exercise_questions`). Sửa câu hỏi trong ngân hàng sau đó không làm thay đổi bài tập và điểm đã có.

## Chạy toàn bộ hệ thống

Ba bước, lệnh nào chạy lại bao nhiêu lần cũng được (máy không có `make` thì dùng `python3 scripts/deploy.py <lệnh>`):

| | macOS, Linux | Windows |
|---|---|---|
| 1. Cài môi trường (máy mới, một lần) | `make install env` | `scripts\install.cmd` |
| 2. Kiểm tra đủ để deploy chưa | `make status` | `py scripts\deploy.py status` |
| 3. Dựng hệ thống | `make deploy` | `py scripts\deploy.py` |

`install` kiểm tra rồi cài những gì máy còn thiếu bằng trình cài gói của hệ điều hành (Homebrew, winget, apt, dnf, pacman, zypper): Docker, JDK 17, Android CLI, Android SDK và một máy ảo; trên Windows cài cả Python. Xem trước sẽ cài gì: `make install ARGS=--dry-run`. `env` tạo `.env` từ `.env.example` (không có bí mật nào phải điền: Auth Service tự tạo khóa ký token). Mac mới: lần đầu gõ `make`, macOS hỏi cài Command Line Tools, đồng ý rồi gõ lại. Chi tiết từng hệ điều hành ở `docs/HUONG-DAN.md`, mục 3.

`status` in từng mục ✓ (đạt), ! (cảnh báo, deploy tự xử lý được) hoặc ✗ (chưa deploy được, kèm cách sửa) rồi kết luận đủ hay chưa; sau đó là tình trạng các container, dữ liệu, máy ảo và app. Chưa đủ thì trả mã lỗi, nên `make status && make deploy` chỉ deploy khi đủ.

`deploy` cũng tự kiểm tra như vậy trước: còn mục ✗ thì dừng, chưa làm gì. Đủ rồi mới tạo `.env` nếu chưa có, build và chạy các container rồi chờ tất cả healthy, tạo dữ liệu demo, build app Android, mở máy ảo, cài và mở app. Máy không cần phần Android thì thêm `--no-android` (`make deploy ARGS=--no-android`); khi đó máy chỉ cần **Docker** và **Python 3.9 trở lên**, Java, Maven, Node đều chạy trong container. Chạy từng phần: `backend`, `seed`, `android`, `smoke` (tự kiểm tra app trên máy ảo), `stop`, ví dụ `make smoke` hoặc `py scripts\deploy.py smoke`. Gõ `make` để xem danh sách lệnh.

Làm tay, không cần Python:

```bash
cp .env.example .env          # không có bí mật nào phải tạo: Auth Service tự tạo khóa ký token
docker compose up -d --build  # lần đầu mất vài phút để tải Maven và các thư viện
docker compose ps             # chờ tất cả "healthy"
```

- Web: **http://nambede.dev.localhost**. Domain `*.localhost` tự trỏ về máy mình, không cần sửa `/etc/hosts`. Nếu cổng 80 đã bị dùng, đổi `WEB_PORT` trong `.env` và thêm `:<cổng>` vào URL.
- Tài khoản admin mặc định: `admin@nambede.local` / `Admin@123` (đổi bằng `ADMIN_EMAIL`, `ADMIN_PASSWORD` trong `.env` trước lần chạy đầu).
- Swagger chung của cả hệ thống: http://localhost:8000/docs (hoặc http://nambede.dev.localhost/api/docs). Menu phía trên chọn gateway hoặc từng service, mọi lần gọi thử đều đi qua gateway; đăng nhập ở mục Auth Service rồi bấm **Authorize** một lần là dùng được cho cả 4 service.
- **Dữ liệu demo** (`make deploy` đã làm sẵn; riêng bước này: `make seed` hoặc `python3 scripts/demo_data.py`) tạo sẵn 2 giảng viên, 4 sinh viên (một tài khoản VIP), 3 lớp, 15 câu hỏi, 2 bài tập có bài đã nộp và bài làm dở, lượt luyện tập, từ vựng và bảng xếp hạng. Script gọi qua gateway như một client, in ra danh sách tài khoản; chạy lại không tạo trùng.
- Ứng dụng Android: `make android` (Windows: `py scripts\deploy.py android`) build, mở máy ảo, cài và mở app; hoặc mở thư mục `android/` bằng Android Studio rồi bấm Run. App gọi gateway ở `http://10.0.2.2:8000/api/`. Build trong Docker, test, bản release: xem `android/readme.md`.

## Kiểm tra nhanh bằng curl

```bash
G=http://nambede.dev.localhost/api     # hoặc http://localhost:8000/api
TOKEN=$(curl -s -X POST $G/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"admin@nambede.local","password":"Admin@123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["accessToken"])')
curl -s $G/users/me -H "Authorization: Bearer $TOKEN"            # 200: thông tin admin
curl -s -i $G/users/me | head -1                                   # 401: thiếu token

curl -s -X POST $G/auth/register -H 'Content-Type: application/json' \
  -d '{"email":"hs1@nambede.local","password":"Student@123","fullName":"Nguyễn Văn A"}'
STOKEN=$(curl -s -X POST $G/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"hs1@nambede.local","password":"Student@123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["accessToken"])')
curl -s $G/users -H "Authorization: Bearer $STOKEN"                # 403: sinh viên không quản lý người dùng
curl -s $G/classes/ping -H "Authorization: Bearer $STOKEN"         # 200: gateway -> class-service
curl -s $G/exercises/ping -H "Authorization: Bearer $STOKEN"       # 200: gateway -> exercise-service
curl -s $G/topics/ping -H "Authorization: Bearer $STOKEN"          # 200: gateway -> learning-service
curl -s $G/dashboard/student -H "Authorization: Bearer $STOKEN"    # BFF: một request, gateway gom dữ liệu

docker compose stop class-service
curl -s $G/classes/ping -H "Authorization: Bearer $STOKEN"         # 502: class-service is unavailable
docker compose start class-service
```

Lớp học (Phase 2): admin tạo giảng viên, giảng viên tạo lớp, sinh viên tham gia bằng mã lớp. Chạy tiếp sau khối lệnh trên.

```bash
curl -s -X POST $G/users -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"email":"gv1@nambede.local","password":"Teacher@123","fullName":"Trần Thị B","role":"TEACHER"}'
TTOKEN=$(curl -s -X POST $G/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"gv1@nambede.local","password":"Teacher@123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["accessToken"])')
CLASS=$(curl -s -X POST $G/classes -H "Authorization: Bearer $TTOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"Tiếng Anh 10A1"}')
echo "$CLASS"                                                      # có mã lớp, ví dụ "code":"K7M2QX"
ID=$(echo "$CLASS" | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
CODE=$(echo "$CLASS" | python3 -c 'import sys,json;print(json.load(sys.stdin)["code"])')
curl -s -X POST $G/classes/join -H "Authorization: Bearer $STOKEN" -H 'Content-Type: application/json' \
  -d "{\"code\":\"$CODE\"}"                                         # sinh viên tham gia lớp
curl -s $G/classes/$ID/students -H "Authorization: Bearer $TTOKEN" # họ tên do Class Service lấy từ Auth Service
curl -s $G/dashboard/student -H "Authorization: Bearer $STOKEN"    # "classes": 1
```

Ngân hàng câu hỏi (Phase 3): giảng viên tạo chủ đề và câu hỏi trắc nghiệm, sinh viên không xem được câu hỏi. Chạy tiếp sau hai khối lệnh trên.

```bash
TOPIC=$(curl -s -X POST $G/topics -H "Authorization: Bearer $TTOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"Thì hiện tại đơn"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
curl -s -X POST $G/questions -H "Authorization: Bearer $TTOKEN" -H 'Content-Type: application/json' \
  -d "{\"topicId\":$TOPIC,\"content\":\"She ___ to school every day.\",\"optionA\":\"go\",\"optionB\":\"goes\",\"optionC\":\"gone\",\"optionD\":\"going\",\"correctOption\":\"B\"}"
curl -s $G/topics -H "Authorization: Bearer $STOKEN"               # sinh viên xem được chủ đề
curl -s -i $G/questions -H "Authorization: Bearer $STOKEN" | head -1 # 403: sinh viên không xem được câu hỏi
```

Bài tập (Phase 4): giảng viên giao bài từ ngân hàng, sinh viên làm và nộp, sau đó giảng viên sửa câu gốc nhưng điểm không đổi vì bài tập giữ bản sao câu hỏi. Chạy tiếp sau các khối lệnh trên.

```bash
QID=$(curl -s "$G/questions?topicId=$TOPIC" -H "Authorization: Bearer $TTOKEN" | python3 -c 'import sys,json;print(json.load(sys.stdin)[0]["id"])')
DUE=$(python3 -c 'import datetime as d;print((d.datetime.now(d.timezone.utc)+d.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ"))')
EX=$(curl -s -X POST $G/exercises -H "Authorization: Bearer $TTOKEN" -H 'Content-Type: application/json' \
  -d "{\"classId\":$ID,\"title\":\"Bài 1\",\"dueAt\":\"$DUE\",\"questionIds\":[$QID]}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
SUB=$(curl -s -X POST $G/exercises/$EX/start -H "Authorization: Bearer $STOKEN")  # Exercise Service hỏi Class Service: có trong lớp không
SID=$(echo "$SUB" | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
EQ=$(echo "$SUB" | python3 -c 'import sys,json;print(json.load(sys.stdin)["questions"][0]["id"])')
curl -s -X POST $G/submissions/$SID/answer -H "Authorization: Bearer $STOKEN" -H 'Content-Type: application/json' \
  -d "{\"exerciseQuestionId\":$EQ,\"chosenOption\":\"B\"}"                # sinh viên chọn B
curl -s -X PUT $G/questions/$QID -H "Authorization: Bearer $TTOKEN" -H 'Content-Type: application/json' \
  -d "{\"topicId\":$TOPIC,\"content\":\"She ___ to school every day.\",\"optionA\":\"go\",\"optionB\":\"goes\",\"optionC\":\"gone\",\"optionD\":\"going\",\"correctOption\":\"A\"}"
curl -s -X POST $G/submissions/$SID/submit -H "Authorization: Bearer $STOKEN"    # "score":10.00: chấm theo bản sao, đáp án đúng vẫn là B
curl -s $G/exercises/$EX/results -H "Authorization: Bearer $TTOKEN"                # điểm từng sinh viên, tỉ lệ làm đúng từng câu
curl -s $G/dashboard/student -H "Authorization: Bearer $STOKEN"                    # "pendingExercises": 0
```

Luyện tập, từ vựng, streak và xếp hạng (Phase 5): Learning Service hỏi Auth Service gói tài khoản; điểm của bài tập vừa nộp ở trên đã đến qua sự kiện `exercise.submitted` (RabbitMQ). Chạy tiếp sau các khối lệnh trên.

```bash
curl -s $G/practice/limit -H "Authorization: Bearer $STOKEN"       # FREE: tối đa 20 câu mỗi lượt
curl -s -X POST $G/practice/start -H "Authorization: Bearer $STOKEN" -H 'Content-Type: application/json' \
  -d '{"mode":"RANDOM","questionCount":30}'                        # 403: FREE chỉ luyện tối đa 20 câu
ROUND=$(curl -s -X POST $G/practice/start -H "Authorization: Bearer $STOKEN" -H 'Content-Type: application/json' \
  -d "{\"mode\":\"TOPIC\",\"topicId\":$TOPIC,\"questionCount\":5}")
RID=$(echo "$ROUND" | python3 -c 'import sys,json;print(json.load(sys.stdin)["sessionId"])')
PQ=$(echo "$ROUND" | python3 -c 'import sys,json;print(json.load(sys.stdin)["questions"][0]["id"])')
curl -s -X POST $G/practice/submit -H "Authorization: Bearer $STOKEN" -H 'Content-Type: application/json' \
  -d "{\"sessionId\":$RID,\"answers\":[{\"questionId\":$PQ,\"chosenOption\":\"A\"}]}"  # "pointsEarned":11, đáp án, giải thích, streak
curl -s -X POST $G/vocabularies -H "Authorization: Bearer $STOKEN" -H 'Content-Type: application/json' \
  -d '{"word":"persevere","meaning":"kiên trì"}'                   # sổ từ riêng của sinh viên
curl -s $G/streak -H "Authorization: Bearer $STOKEN"               # "currentStreak": 1
curl -s $G/ranking/weekly -H "Authorization: Bearer $STOKEN"       # 32 điểm: 21 từ bài tập, 11 từ lượt luyện tập
SUID=$(curl -s $G/users/me -H "Authorization: Bearer $STOKEN" | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
curl -s -X PUT $G/users/$SUID/account-type -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"accountType":"VIP"}'                                       # admin nâng sinh viên lên VIP
curl -s $G/practice/limit -H "Authorization: Bearer $STOKEN"       # VIP: tối đa 50 câu mỗi lượt
curl -s $G/dashboard/student -H "Authorization: Bearer $STOKEN"    # gộp đủ 4 service: classes, pendingExercises, streak, points, weeklyRank
```

Tài khoản và nhập câu hỏi từ Excel (Phase 6): giảng viên tự đổi họ tên, mật khẩu, rồi nhập câu hỏi từ file mẫu. Chạy tiếp sau các khối lệnh trên.

```bash
curl -s -X PUT $G/users/me -H "Authorization: Bearer $TTOKEN" -H 'Content-Type: application/json' \
  -d '{"fullName":"Trần Thị Bích"}'                                # tự đổi họ tên
curl -s -o /dev/null -w '%{http_code}\n' -X PUT $G/users/me/password -H "Authorization: Bearer $TTOKEN" \
  -H 'Content-Type: application/json' -d '{"currentPassword":"Teacher@123","newPassword":"Teacher@456"}'  # 204, sai mật khẩu cũ thì 403
curl -s -o mau-cau-hoi.xlsx $G/questions/import/template -H "Authorization: Bearer $TTOKEN"   # file Excel mẫu
curl -s -X POST "$G/questions/import?topicId=$TOPIC&dryRun=true" -H "Authorization: Bearer $TTOKEN" \
  -F "file=@mau-cau-hoi.xlsx"                                      # xem trước: câu ví dụ đầu trùng câu đã có, câu thứ hai nhập được
curl -s -X POST "$G/questions/import?topicId=$TOPIC" -H "Authorization: Bearer $TTOKEN" \
  -F "file=@mau-cau-hoi.xlsx"                                      # "imported": 1
```

## Phát triển

| Việc | Lệnh |
|---|---|
| Build lại một service | `docker compose up -d --build auth-service` |
| Xem log | `docker compose logs -f gateway` |
| Lần theo một request qua mọi service | `docker compose logs \| grep <X-Request-ID>` (mã nằm trong header trả về của gateway) |
| Build Java nhanh, bỏ test | đặt `SKIP_TESTS=true` trong `.env` |
| Test service Java (không cần cài Java) | xem README trong `services/<service>` |
| Test gateway / learning-service | `cd services/gateway && uv run pytest` |
| Test web | `cd web && npm test` (Vitest) |
| Kiểm thử toàn hệ thống (đang chạy) | `python3 scripts/system_test.py`: qua gateway như client, có kiểm tra sự kiện qua RabbitMQ |
| Giao diện với hot reload | `cd web && npm run dev` (http://localhost:5173) |
| Build và test Android trong Docker | xem `android/readme.md` |
| Tạo dữ liệu demo | `make seed`, hoặc `python3 scripts/demo_data.py --api http://<máy>:8000/api` khi gateway ở máy khác |
| Tự kiểm tra app Android trên máy ảo | `make smoke`: đăng nhập, mở từng màn, ảnh ở `android/app/build/smoke/` |
| Xóa toàn bộ dữ liệu, tạo lại 4 database | `docker compose down -v` |

**CI**: `.gitlab-ci.yml` có 9 job: `auth-service`, `class-service`, `exercise-service` (Maven `verify`), `gateway`, `learning-service`, `notification-service` (`pytest`), `web` (lint, unit test và build), `android` (unit test, so ảnh màn hình, APK debug và release để tải về), `system-test` (dựng cả hệ thống bằng Docker-in-Docker rồi chạy `scripts/system_test.py`; cần runner cho phép `privileged`). Mỗi job chỉ chạy khi thư mục của nó thay đổi. GitLab cần một runner dùng Docker; chạy thử một job trên máy mình: `npx gitlab-ci-local gateway`.

Thêm một service mới (Notification Service là ví dụ đầy đủ): tạo thư mục trong `services/`, thêm database vào `infra/postgres/init/01-create-databases.sql` (volume cũ không chạy lại file này, nên service nên tự tạo database của mình như `notification-service/.../ensure_db.py`), thêm service và healthcheck vào `docker-compose.yml`, khai báo tiền tố trong `services/gateway/src/gateway/routes.py` và bản mô tả API trong `SPECS` của `docs.py`, thêm cổng vào `FIXED_PORTS` và tên vào `SERVICES` trong `scripts/deploy.py`, thêm job vào `.gitlab-ci.yml`.

## Lộ trình

| Phase | Nội dung |
|---|---|
| 1 (xong) | Hạ tầng Docker, Gateway, Auth Service, khung Class / Exercise / Learning, web đăng nhập và quản lý người dùng |
| 2 (xong) | Class Service: tạo lớp, mã lớp, sinh viên tham gia và rời lớp; trang lớp học cho từng vai trò; sidebar cho admin |
| UI (xong) | Giao diện theo dự án rental: logo Trường Đại học Quy Nhơn, trang đăng nhập có ảnh cổng trường, chế độ sáng / tối |
| 3 (xong) | Learning Service: chủ đề và ngân hàng câu hỏi trắc nghiệm dùng chung; trang Ngân hàng câu hỏi cho giảng viên và admin |
| 4 (xong) | Exercise Service: giao bài (sao chép câu hỏi), làm bài, nộp bài, chấm điểm thang 10; trang Bài tập, Giao bài tập, Kết quả cho giảng viên; trang Làm bài và xem đáp án cho sinh viên |
| 5 (xong) | Learning Service: luyện tập ngẫu nhiên hoặc theo chủ đề (FREE 20 câu, VIP 50 câu mỗi lượt), sổ từ vựng, streak, điểm hoạt động, bảng xếp hạng tuần; Exercise Service báo điểm bài tập; dashboard gộp đủ 4 service |
| 6 (xong) | Hoàn thiện web: trang Tài khoản của tôi (đổi họ tên, mật khẩu), nhập câu hỏi từ Excel hoặc CSV, tên trang trên tab, tải trang theo nhu cầu |
| 7 (xong) | Ứng dụng Android cho sinh viên: đăng nhập, tổng quan (dashboard BFF), lớp, bài tập, luyện tập FREE / VIP, xếp hạng tuần; gọi cùng gateway và JWT |
| 8 (xong) | Làm thêm: Android có sổ từ vựng và màn Tài khoản, bản release thu gọn bằng R8; script dữ liệu demo; CI trên GitLab cho mọi thành phần |
| 9 (xong) | Sửa lỗi và bảo mật: mật khẩu tối đa 72 byte (không còn 500), gateway giữ tên file tải về, JWT của Android không nằm trong bản sao lưu, unit test cho web, cổng của service và database chỉ mở trên `127.0.0.1`, chặn đăng nhập sau 5 lần sai mật khẩu |
| 10 (xong) | Sự kiện qua RabbitMQ: nộp bài phát `exercise.submitted` qua bảng outbox (không mất điểm khi Learning Service hay RabbitMQ tắt, bỏ được phụ thuộc hai chiều Exercise ↔ Learning); xóa người dùng phát `user.deleted`, Class và Learning Service dọn dữ liệu; dead-letter queue; `scripts/system_test.py` kiểm thử toàn hệ thống qua gateway |
| 11 (xong) | Notification Service (FastAPI, `notification_db`) chỉ nhận sự kiện: thông báo bài tập mới (`exercise.assigned`), nhắc bài sắp hết hạn; chuông thông báo trên web cho sinh viên; `X-Request-ID` đi từ gateway qua mọi service và qua RabbitMQ, có trên mọi dòng log; job `system-test` trong CI chạy cả hệ thống |
| 12 (xong) | JWT ký RS256 chỉ ở Auth Service (khóa tự tạo, lưu trong `auth_db`), mọi nơi khác kiểm tra bằng khóa công khai `/.well-known/jwks.json`, bỏ `JWT_SECRET`; `token_version` và `GET /auth/session`: khóa tài khoản hay đổi vai trò thì token cũ hết dùng được trong vòng 10 giây |
