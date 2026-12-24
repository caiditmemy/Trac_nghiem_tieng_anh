# Bài 12. Kiểm thử và CI

## Mục tiêu

- Biết mỗi thành phần có những loại test nào, chạy ở đâu, kiểm tra điều gì.
- Chạy test của từng thành phần mà không cần cài Java, Python hay Node lên máy.
- Viết được một test mới cho service Spring Boot và cho service FastAPI.
- Hiểu pipeline CI trên GitLab và chạy thử nó trên máy mình.

## 1. Kim tự tháp test của dự án

```mermaid
flowchart TB
    e2e["Smoke test trên máy ảo<br/>make smoke: đăng nhập app, mở từng màn"]
    integ["Test gọi hệ thống thật<br/>LiveGatewayTest (Android), demo_data.py, khối curl trong README"]
    unit["Unit test từng service và client<br/>Spring: MockMvc + Mockito · FastAPI: TestClient + SQLite · Android: JUnit + Paparazzi"]
    e2e --> integ --> unit
```

Càng xuống dưới càng nhiều test, chạy càng nhanh, không cần cả hệ thống. Càng lên trên càng ít test nhưng chứng minh được các phần ghép với nhau chạy đúng.

| Thành phần | Số test | Công cụ | Cần database? |
|---|---|---|---|
| Auth Service | 48 | JUnit 5, Spring MockMvc, Mockito | Không |
| Class Service | 45 | JUnit 5, MockMvc, Mockito | Không |
| Exercise Service | 34 | JUnit 5, MockMvc, Mockito | Không |
| Gateway | 28 | pytest, FastAPI TestClient, respx (giả lập service phía sau) | Không |
| Learning Service | 39 | pytest, TestClient, SQLite trong bộ nhớ | SQLite thay PostgreSQL |
| Notification Service | 10 | pytest, TestClient, SQLite trong bộ nhớ; sự kiện đưa thẳng vào `events.handle` | SQLite thay PostgreSQL |
| Web | 22 + lint + kiểm tra kiểu + build | Vitest, Testing Library, oxlint, TypeScript, Vite | Không |
| Android | 32 | JUnit, MockWebServer, Paparazzi (ảnh màn hình) | Không |
| Toàn hệ thống | `scripts/system_test.py` | Gọi gateway như một client, chờ sự kiện đi qua RabbitMQ thật | Cả hệ thống đang chạy |

## 2. Chạy test

Không cần cài gì ngoài Docker: mỗi lệnh chạy test trong đúng image mà service dùng.

```bash
# Một service Spring Boot (đổi auth-service thành class-service, exercise-service)
cd services/auth-service
docker run --rm -v "$PWD":/workspace -v nambede-m2:/root/.m2 -w /workspace \
  eclipse-temurin:17-jdk-noble ./mvnw -B -ntp verify

# Gateway hoặc Learning Service (máy có uv thì chạy thẳng: uv run pytest)
cd services/learning-service
docker run --rm -v "$PWD":/app -w /app -e UV_PROJECT_ENVIRONMENT=/tmp/venv \
  ghcr.io/astral-sh/uv:0.12.21-python3.12-trixie-slim uv run --locked pytest -q

# Web (máy có Node 24)
cd web && npm ci && npm run lint && npm test && npm run build
```

Android có lệnh riêng trong [`android/readme.md`](../../android/readme.md). Chạy đúng như CI, cho mọi thành phần cùng lúc: `npx gitlab-ci-local` ở thư mục gốc (mục 5).

## 3. Test một service Spring Boot

Test của các service Spring **không cần database**: chúng dựng riêng lớp web (controller, bảo mật, xử lý lỗi) bằng `@WebMvcTest`, còn tầng service thì thay bằng đối tượng giả `@MockitoBean`. Token trong test được tạo bằng chính `JwtService` của service với một cặp khóa RSA dành cho test (`TestKeys`), nên kiểm tra được cả phân quyền. Trích `auth-service/src/test/java/.../user/UserControllerTest.java`:

```java
@WebMvcTest(controllers = UserController.class)
@Import({SecurityConfig.class, JwtService.class, TestKeys.class})
class UserControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JwtService jwtService;

    @MockitoBean
    private UserService userService;

    private String bearer(long userId, Role role) {
        return "Bearer " + jwtService.issue(userId, "user" + userId + "@nambede.local", "User " + userId, role, 0);
    }

    @Test
    void listAsStudentReturns403() throws Exception {
        mockMvc.perform(get("/users").header(HttpHeaders.AUTHORIZATION, bearer(2L, Role.STUDENT)))
                .andExpect(status().isForbidden())
                .andExpect(jsonPath("$.status").value(403));
    }
}
```

Class và Exercise Service không có phần tạo token, nên test của chúng tự ký token RS256 bằng lớp trợ giúp `TestTokens.bearer(userId, role)`, và `TestTokens.Keys` thay bộ khóa công khai (lẽ ra đọc từ Auth Service) bằng khóa test. Ba câu hỏi một test controller nên trả lời: không có token thì sao (401), sai vai trò thì sao (403), đúng thì trả gì (200 và JSON).

## 4. Test một service FastAPI

Learning Service chạy test trên **SQLite trong bộ nhớ** thay cho PostgreSQL, mỗi test có database sạch. Thời gian được "đóng băng" bằng cách thay hàm lấy giờ hiện tại, nhờ vậy test được streak qua nhiều ngày và bảng xếp hạng theo tuần mà không phải chờ. File [`tests/conftest.py`](../../services/learning-service/tests/conftest.py) chuẩn bị những thứ này cho mọi test.

Gateway thì không có database; test dùng **respx** để giả lập các service phía sau, ví dụ cho Auth Service trả lỗi kết nối để kiểm tra gateway trả 502, hay cho một service tắt để kiểm tra dashboard vẫn trả phần còn lại.

## 5. CI trên GitLab

File [`.gitlab-ci.yml`](../../.gitlab-ci.yml) có 9 job: mỗi thành phần một job, chạy trong cùng image với Dockerfile, và một job kiểm thử toàn hệ thống:

| Job | Làm gì |
|---|---|
| `auth-service`, `class-service`, `exercise-service` | `./mvnw verify`: biên dịch, chạy test, đóng gói jar |
| `gateway`, `learning-service`, `notification-service` | `uv run --locked pytest` với đúng phiên bản thư viện trong `uv.lock` |
| `web` | `npm ci`, lint, unit test, kiểm tra kiểu, build |
| `android` | Unit test, so ảnh màn hình với ảnh đã lưu, build APK debug và release để tải về |
| `system-test` | Docker-in-Docker: `docker compose up --build --wait` cả hệ thống, rồi `scripts/system_test.py` gọi gateway như một client (thông báo, điểm qua RabbitMQ, nhắc hạn nộp, xóa người dùng, `X-Request-ID`). Log mọi container ở Artifacts. Cần runner cho phép `privileged` |

- Mỗi job có `rules: changes`: chỉ chạy khi thư mục của nó (hoặc file CI) thay đổi, nên sửa web không phải đợi build Android.
- Kết quả test hiện ở tab **Tests** của pipeline (báo cáo JUnit). APK tải ở mục **Artifacts** của job `android`.
- Chạy thử một job trên máy mình (cần Docker và Node): `npx gitlab-ci-local gateway`.

## 6. Test ảnh màn hình và smoke test

- **Paparazzi** vẽ các màn Android với dữ liệu mẫu ngay trong unit test, không cần máy ảo, rồi so từng điểm ảnh với ảnh đã lưu trong `android/app/src/test/snapshots/images`. Sửa giao diện mà không cập nhật ảnh thì CI báo lỗi; cố ý đổi giao diện thì chạy `recordPaparazziDebug` để lưu ảnh mới.
- **`make smoke`** chạy trên máy ảo thật với hệ thống thật: xóa dữ liệu app, đăng nhập `student1`, mở Tổng quan, 4 tab và màn Tài khoản, kiểm tra tiêu đề từng màn và chụp ảnh. Script đọc màn hình bằng `android layout` của Android CLI (hoặc `uiautomator` khi không có CLI) rồi bấm bằng `adb`.

## Thực hành

1. Chạy test của Class Service. Đếm số test trong báo cáo cuối của Maven, so với bảng ở mục 1.
2. Mở một file test của Learning Service, tìm test về xếp hạng tuần. Test làm sao để có 2 sinh viên bằng điểm nhau?
3. Sửa tạm một chuỗi trong màn Tổng quan của Android rồi chạy `verifyPaparazziDebug`: test báo gì? Hoàn tác thay đổi.
4. Viết thêm một test cho gateway: gọi `GET /api/classes` không kèm token phải nhận 401 với JSON có `status`, `error`, `message`, `path`.

## Câu hỏi ôn tập

1. Vì sao test controller của Spring không cần database mà vẫn kiểm tra được phân quyền?
2. "Đóng băng" thời gian trong test Learning Service giải quyết vấn đề gì?
3. Lợi ích của `rules: changes` trong CI là gì? Có rủi ro gì không?
4. Unit test và smoke test bắt được những loại lỗi khác nhau thế nào? Cho mỗi loại một ví dụ.
