# Bài 6. Giải phẫu một service FastAPI: Learning Service

## Mục tiêu

- Nắm cấu trúc một service FastAPI: app, router, dependency, schema, model, migration.
- Hiểu cách FastAPI kiểm tra dữ liệu và tự sinh Swagger từ type hint.
- Đọc được các nghiệp vụ chính: ngân hàng câu hỏi, nhập Excel / CSV, luyện tập, streak, điểm, xếp hạng tuần.
- Thấy cách xử lý thời gian theo múi giờ Việt Nam và cách test những thứ phụ thuộc thời gian.

## Đọc code

Thư mục gốc: `services/learning-service/src/learning_service/`.

1. `main.py`: tạo app, gắn router, `/health`.
2. `routers/topics.py`: router ngắn nhất, đọc trước để quen.
3. `schemas.py`, `models.py`, `db.py`: dữ liệu vào ra, bảng, phiên database.
4. `security.py`: người dùng hiện tại, vai trò (bài 3).
5. `routers/practice.py`, `progress.py`, `clock.py`: luyện tập, điểm, streak.
6. `routers/ranking.py`: xếp hạng tuần.
7. `question_import.py`, `routers/questions.py`: nhập câu hỏi từ file.
8. `auth_client.py`: gọi Auth Service. `events.py`: nhận sự kiện từ RabbitMQ.

## 1. Cấu trúc

| File | Vai trò |
|---|---|
| `main.py` | Tạo `FastAPI(...)`, đăng ký xử lý lỗi, `GET /health`, gắn các router |
| `config.py` | `Settings` đọc biến môi trường (`DATABASE_URL`, `JWKS_URL` và địa chỉ Auth Service, `RABBITMQ_URL`, `APP_TIMEZONE`) |
| `db.py` | `engine`, `SessionLocal`, dependency `get_db()` |
| `models.py` | 7 bảng SQLAlchemy |
| `schemas.py` | Dữ liệu vào ra (pydantic), JSON dạng camelCase |
| `security.py` | Kiểm tra JWT, `SignedIn`, `Staff`, `Student` |
| `errors.py` | `ApiError` và JSON lỗi chung |
| `clock.py` | Giờ hiện tại, ngày theo giờ Việt Nam, đầu tuần |
| `progress.py` | Điểm hoạt động, streak, xếp hạng |
| `question_import.py` | Đọc .xlsx / .csv, kiểm tra từng dòng, file mẫu |
| `auth_client.py` | Gọi Auth Service bằng httpx |
| `events.py` | Nhận `exercise.submitted`, `user.deleted` từ RabbitMQ trên một luồng nền; tự kết nối lại |
| `requestid.py` | Mã `X-Request-ID` của mỗi request (nhận từ gateway), cấu hình log để mỗi dòng có mã đó |
| `routers/*.py` | Mỗi file một nhóm API: `topics`, `questions`, `practice`, `vocabularies`, `streak`, `ranking` |

## 2. FastAPI trong một route

```python
router = APIRouter(prefix="/topics", tags=["Chủ đề"])

@router.post("", summary="Tạo chủ đề; ...", status_code=201, response_model=TopicOut)
def create_topic(body: TopicIn, user: Staff, db: Db) -> TopicOut:
    ensure_unique_name(db, body.name)
    topic = Topic(name=body.name, description=body.description or None, created_by=user.id)
    db.add(topic)
    db.commit()
    db.refresh(topic)
    return to_out(topic, 0, auth_client.lookup_names([user.id], user.authorization))
```

Dòng cuối trả chủ đề vừa tạo (0 câu hỏi) kèm họ tên người tạo, lấy từ Auth Service bằng token của chính người gọi.

Mỗi tham số của hàm là một lời yêu cầu với FastAPI:

| Tham số | FastAPI làm gì trước khi gọi hàm |
|---|---|
| `body: TopicIn` | Đọc body JSON, kiểm tra theo schema `TopicIn`, sai thì trả 400 |
| `user: Staff` | Chạy dependency: kiểm tra JWT, kiểm tra vai trò TEACHER hoặc ADMIN (bài 3) |
| `db: Db` | Mở một phiên database cho request này, đóng khi xong |

`response_model` quyết định JSON trả về (trường thừa bị bỏ), `status_code=201` đặt mã trả về. Cũng từ những type hint đó, FastAPI **tự sinh tài liệu OpenAPI** cho Swagger (bài 2): không phải viết tài liệu riêng.

## 3. Database: SQLAlchemy và Alembic

```python
engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

def get_db():
    with SessionLocal() as session:   # một phiên cho mỗi request, tự đóng
        yield session
```

| Bảng | Lưu gì |
|---|---|
| `topics`, `questions` | Chủ đề và ngân hàng câu hỏi. `questions.topic_id` có khóa ngoại `RESTRICT`: không xóa được chủ đề còn câu hỏi |
| `practice_sessions`, `practice_answers` | Lượt luyện tập và **bản sao** các câu hỏi của lượt, giống ý tưởng ở Exercise Service |
| `vocabularies` | Sổ từ riêng của từng sinh viên, duy nhất theo `(student_id, word)` |
| `student_streak` | Chuỗi ngày học hiện tại, dài nhất, ngày học gần nhất |
| `student_points` | Mỗi lần nhận điểm một dòng, có `source_key` duy nhất (`PRACTICE:12`, `EXERCISE:50`) |

**Alembic** là công cụ migration của SQLAlchemy, giữ vai trò như Flyway bên Java. Các phiên bản nằm trong `alembic/versions/` (`0001_baseline`, `0002_question_bank`, `0003_practice_vocabulary_progress`). Container chạy `alembic upgrade head` trước khi khởi động API (`Dockerfile`), nên database luôn được nâng lên phiên bản mới nhất. Thêm bảng mới: sửa `models.py`, chạy `alembic revision --autogenerate -m "..."`, đọc lại file sinh ra, rồi `alembic check` để chắc model và migration khớp nhau.

## 4. Schema: JSON camelCase, Python snake_case

```python
class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, str_strip_whitespace=True)
```

- Code Python viết `correct_option`, JSON trao đổi với client là `correctOption`: cùng quy ước với các service Java.
- `str_strip_whitespace` cắt khoảng trắng hai đầu: nội dung `"   "` trở thành rỗng và bị từ chối.
- `Option = Literal["A", "B", "C", "D"]`: gửi `"E"` là bị 400.
- FastAPI mặc định trả **422** khi dữ liệu sai; dự án đổi thành **400** trong `errors.py` để giống phía Java.

## 5. Ngân hàng câu hỏi và nhập từ file

Chỉ giảng viên và admin xem được ngân hàng (sinh viên xem là lộ đáp án). Sửa, xóa: chỉ người soạn hoặc admin (`ensure_can_edit`).

`POST /questions/import?topicId=1&dryRun=true` nhận file `.xlsx` hoặc `.csv`:

- Dòng 1 là tiêu đề và luôn được bỏ qua; các cột đọc theo vị trí: Câu hỏi, Đáp án A, B, C, D, Đáp án đúng, Giải thích.
- Giới hạn: 200 câu, 1 MB (1.000.000 byte). CSV phải là UTF-8 (có BOM hay không đều được).
- Mỗi dòng được kiểm tra và gắn mã lỗi: `content_missing`, `option_a_missing`…, `correct_option_invalid`, `too_long`, `duplicate`.
- `dryRun=true` chỉ báo cáo, không lưu. **Không truyền `dryRun` là lưu thật** (mặc định `false`): web luôn gọi xem trước rồi mới lưu.

Phát hiện câu trùng, kể cả trùng một dòng trước đó trong cùng file:

```python
known = {question_import.same_question_key(content) for content in db.scalars(select(Question.content).where(Question.topic_id == topic.id))}
for row in rows:
    key = question_import.same_question_key(row.content)
    if row.content and key in known:
        row.problems.append("duplicate")
    if not row.problems:
        known.add(key)  # a broken row does not block a later, correct copy of the same question

def same_question_key(content: str) -> str:
    return " ".join(content.split()).lower()   # bỏ khoảng trắng thừa, không phân biệt hoa thường
```

## 6. Luyện tập: hỏi Auth Service gói FREE / VIP

```python
def practice_limit(user: CurrentUser) -> PracticeLimitOut:
    """Learning Service asks Auth Service every time, so a switch to VIP applies at once. No answer: FREE."""
    account_type = auth_client.account_type(user.id, user.authorization)
    effective = account_type or "FREE"
    return PracticeLimitOut(account_type=effective, max_questions=MAX_QUESTIONS[effective],
                            account_type_checked=account_type is not None)
```

- `MAX_QUESTIONS = {"FREE": 20, "VIP": 50}`. Xin nhiều hơn gói cho phép: 403.
- Hỏi Auth Service **mỗi lần**: admin chuyển sang VIP là có hiệu lực ngay, không phải đăng nhập lại.
- Auth Service không trả lời: tạm tính **FREE** và báo `accountTypeChecked: false`. Đây là chọn lựa an toàn: không vì Auth tắt mà cho ai cũng thành VIP, cũng không chặn hẳn việc luyện tập.
- Câu hỏi lấy ngẫu nhiên (`ORDER BY random()`), cả ngân hàng hoặc một chủ đề, rồi **chép vào lượt luyện tập**. Ngân hàng có ít câu hơn số xin thì lấy hết.
- Nộp: chấm theo bản sao; điểm thang 10; **+10 điểm hoạt động mỗi lượt, +1 mỗi câu đúng**; tính một ngày học.

## 7. Thời gian, streak, điểm, xếp hạng

**Thời gian**: mọi chỗ hỏi giờ qua `clock.now()` (giờ UTC). Ngày "hôm nay" tính theo `Asia/Ho_Chi_Minh`: sinh viên học lúc 23 giờ ngày 1 theo giờ Việt Nam là ngày 1, dù giờ UTC đã là 16 giờ ngày 1, còn học lúc 1 giờ sáng ngày 2 là ngày 2.

**Streak** (`progress.record_active_day`): học ngày liền sau ngày học gần nhất thì chuỗi +1; cách quãng thì về 1; chuỗi dài nhất luôn được giữ. Khi đọc, chuỗi hiện tại chỉ còn giá trị nếu ngày học gần nhất là hôm nay hoặc hôm qua. Ba việc được tính là một ngày học: nộp lượt luyện tập, nộp bài tập, lưu từ mới.

**Điểm** (`progress.award`): mỗi nguồn điểm có một khóa duy nhất. Gặp khóa đã có thì không cộng nữa, nên báo điểm hai lần cho cùng một bài vẫn chỉ được một lần (bài 5).

**Xếp hạng tuần** (`routers/ranking.py`): tổng điểm từ thứ Hai 0 giờ tới hết Chủ nhật, giờ Việt Nam. Bằng điểm thì **cùng hạng** (1, 2, 2, 4):

```python
ranked: list[tuple[int, int, int]] = []
for position, (student_id, points) in enumerate(rows, start=1):
    rank = ranked[-1][0] if ranked and ranked[-1][2] == points else position
    ranked.append((rank, student_id, int(points)))
```

Họ tên trong bảng xếp hạng lấy từ Auth Service (`/users/lookup`); Auth tắt thì bảng vẫn có, chỉ thiếu họ tên.

## 8. Nhận sự kiện

Điểm bài tập và việc dọn dữ liệu khi xóa người dùng không đến qua HTTP mà qua RabbitMQ (bài 8, mục 7). `events.py` có hai phần:

- `handle(db, event)`: hàm thường, nhận một phiên database và một sự kiện, nên test gọi thẳng được mà không cần RabbitMQ. `exercise.submitted` cộng điểm bằng `progress.award` (khóa `EXERCISE:<id>`, nhận trùng không cộng hai lần); `user.deleted` của một sinh viên xóa lượt luyện tập, từ vựng, streak và điểm.
- `Consumer`: một luồng nền dùng thư viện `pika`, được bật trong `lifespan` của app khi có `RABBITMQ_URL`. Mỗi message được xử lý trong một transaction riêng rồi mới `ack`; lỗi thì trả lại queue. RabbitMQ tắt thì luồng đợi 5 giây rồi kết nối lại, còn API HTTP vẫn chạy bình thường; `GET /health` báo thêm `"events": "UP"` hoặc `"DOWN"`.

Trước Phase 10, chỗ này là API nội bộ `POST /activities/exercise` mà Exercise Service gọi, rồi Learning Service phải gọi ngược lại Exercise Service để đọc bài làm.

## 9. Test

`tests/conftest.py` chuẩn bị cho mọi test:

- Đặt một `DATABASE_URL` không tồn tại trước khi import app; tạo một cặp khóa RSA cho test, ký token RS256 bằng khóa đó và thay bộ khóa công khai (`security.public_keys`) bằng bản chỉ có khóa test.
- Fixture `bank` tạo database **SQLite trong bộ nhớ** (`StaticPool` để mọi kết nối dùng chung một database), tạo bảng bằng `Base.metadata.create_all`, rồi thay dependency: `app.dependency_overrides[get_db] = ...`.
- Lời gọi sang Auth Service được thay bằng hàm giả (`monkeypatch`), nên test không cần service nào chạy.

`tests/test_progress.py` dùng một **đồng hồ giả** bắt đầu lúc 10 giờ sáng thứ Năm 01/10/2026 (giờ Việt Nam) và có hàm `advance()`. Nhờ vậy test được streak qua nhiều ngày, hay bảng xếp hạng không tính tuần trước, trong vài mili giây.

| File | Số test | Nội dung |
|---|---|---|
| `test_learning.py` | 4 | ping, token sai, `/health` |
| `test_question_bank.py` | 10 hàm (12 trường hợp) | Chủ đề, câu hỏi, quyền tác giả, lọc, sinh viên bị 403 |
| `test_import.py` | 7 hàm (10 trường hợp) | File mẫu, xem trước, nhập thật, trùng, CSV có BOM, file hỏng |
| `test_progress.py` | 11 hàm (13 trường hợp) | Giới hạn FREE / VIP, chấm điểm, streak qua ngày, xếp hạng 1, 2, 2, điểm bài tập chỉ một lần, sổ từ |

## Thực hành

1. Trong Swagger, `POST /practice/start` với `questionCount: 30` bằng token `student1` (FREE). Mã lỗi và thông báo? Làm lại với `student2` (VIP).
2. Tắt Auth Service, gọi `GET /practice/limit` bằng token còn hạn. Đọc `accountTypeChecked`. Bật lại.
3. Tạo một file CSV 3 dòng: một câu đúng, một câu trùng câu đã có, một câu thiếu đáp án C. Nhập với `dryRun=true` và đọc `problems` từng dòng.
4. Đọc `test_progress.py`, tìm test streak. Viết thêm một test: học thứ Hai, nghỉ thứ Ba, học thứ Tư thì chuỗi hiện tại bằng mấy?
5. Thêm một trường mới vào câu hỏi (ví dụ `difficulty`: dễ, vừa, khó): sửa model, tạo migration bằng Alembic, sửa schema, chạy test. (Có trong bài tập lớn.)

## Câu hỏi ôn tập

1. FastAPI dùng type hint của tham số để làm những việc gì?
2. Vì sao Learning Service hỏi Auth Service gói tài khoản mỗi lần, thay vì đọc từ JWT?
3. Vì sao Auth Service tắt thì tạm tính FREE chứ không trả lỗi?
4. Một sinh viên học lúc 23 giờ 30 rồi học tiếp lúc 0 giờ 30 (giờ Việt Nam). Streak tính đó là một ngày hay hai ngày, vì sao?
5. Bằng điểm thì xếp hạng thế nào? Chỉ ra dòng code làm điều đó.
