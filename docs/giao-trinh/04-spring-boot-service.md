# Bài 4. Giải phẫu một service Spring Boot: Class Service

## Mục tiêu

- Nắm cấu trúc chung của 3 service Spring Boot trong dự án: controller, service, repository, entity, DTO, cấu hình.
- Lần theo một request từ HTTP tới database và quay về.
- Hiểu migration bằng Flyway, kiểm tra dữ liệu bằng Bean Validation, xử lý lỗi tập trung.
- Thấy một service gọi service khác (lấy họ tên từ Auth Service) và vẫn chạy khi service kia tắt.
- Đọc và viết test cho tầng controller và tầng service.

Class Service được chọn vì nhỏ mà đủ mọi thành phần. Auth và Exercise Service có cùng cấu trúc.

## Đọc code

Thư mục gốc: `services/class-service/src/main/java/vn/edu/qnu/st/nambede/classroom/`. Nên đọc theo thứ tự:

1. `classes/ClassController.java`: các API.
2. `classes/ClassService.java`: quy tắc nghiệp vụ.
3. `classes/Classroom.java`, `classes/ClassMember.java`: entity, ánh xạ tới bảng.
4. `classes/ClassroomRepository.java`, `classes/ClassMemberRepository.java`: truy vấn.
5. `src/main/resources/db/migration/V1__init.sql`: tạo bảng.
6. `auth/AuthClient.java`: gọi Auth Service.
7. `common/GlobalExceptionHandler.java`: đổi lỗi thành JSON.

## 1. Cấu trúc

| Gói | File | Vai trò |
|---|---|---|
| (gốc) | `ClassServiceApplication.java` | Điểm khởi động Spring Boot |
| `classes` | `ClassController` | Nhận HTTP, đọc tham số, gọi service, trả JSON |
| | `ClassService` | Quy tắc nghiệp vụ: ai được làm gì, sinh mã lớp, tham gia lớp |
| | `Classroom`, `ClassMember` | Entity JPA: một đối tượng Java ứng với một dòng trong bảng |
| | `ClassroomRepository`, `ClassMemberRepository` | Truy vấn database (Spring Data JPA) |
| | `ClassCodeGenerator` | Sinh mã lớp 6 ký tự |
| `classes/dto` | `ClassRequest`, `ClassResponse`, `JoinClassRequest`… | Hình dạng JSON vào và ra (Java record) |
| `auth` | `AuthClient`, `UserSummary` | Gọi Auth Service lấy họ tên |
| `common` | `ApiError`, `ApiException`, `GlobalExceptionHandler` | Lỗi dạng JSON chung |
| `config` | `SecurityConfig`, `OpenApiConfig` | Quy tắc bảo mật; mô tả Swagger |
| `jwt`, `security` | `JwtService`, `JwtAuthenticationFilter`, `AuthUser`, `JsonAuthErrors` | Kiểm tra JWT (bài 3) |

Nguyên tắc chia tầng: **controller mỏng** (chỉ nói chuyện HTTP), **service dày** (giữ mọi quy tắc), **repository** chỉ truy vấn. Nhờ vậy quy tắc nghiệp vụ test được mà không cần HTTP hay database.

Lớp tên `Classroom` chứ không phải `Class` vì `Class` trùng với `java.lang.Class`; gói gốc tên `classroom` vì `class` là từ khóa của Java.

## 2. Một request đi qua các tầng

Sinh viên nhập mã `jhaaq3` để tham gia lớp:

```mermaid
sequenceDiagram
    participant G as Gateway
    participant F as JwtAuthenticationFilter
    participant C as ClassController
    participant S as ClassService
    participant R as Repositories
    participant DB as class_db
    G->>F: POST /classes/join {"code":"jhaaq3"} + Bearer token
    F->>F: kiểm tra token, đặt AuthUser vào SecurityContext
    F->>C: SecurityConfig: POST /classes/join cần STUDENT, đạt
    C->>C: @Valid JoinClassRequest: code không rỗng, tối đa 12 ký tự
    C->>S: join("jhaaq3", caller, authorization)
    S->>R: findByCode("JHAAQ3")
    R->>DB: SELECT ... FROM classes WHERE code = ?
    S->>R: existsByClassIdAndStudentId(...)
    S->>R: save(new ClassMember(classId, studentId))
    R->>DB: INSERT INTO class_students ...
    S-->>C: ClassResponse
    C-->>G: 200 JSON
```

## 3. Controller

```java
@RestController
@RequestMapping("/classes")
public class ClassController {

    @PostMapping("/join")
    public ClassResponse join(@Valid @RequestBody JoinClassRequest request, @AuthenticationPrincipal AuthUser caller,
            @RequestHeader(HttpHeaders.AUTHORIZATION) String authorization) {
        return classService.join(request.code(), caller, authorization);
    }
}
```

| Annotation | Ý nghĩa |
|---|---|
| `@RestController` | Lớp này nhận HTTP, giá trị trả về được đổi thành JSON |
| `@RequestMapping("/classes")` | Tiền tố chung của mọi API trong lớp |
| `@GetMapping`, `@PostMapping("/join")`… | Method HTTP và đường dẫn của một API |
| `@RequestBody` + `@Valid` | Đọc body JSON thành record và kiểm tra theo các annotation trong record |
| `@PathVariable Long id` | Lấy `{id}` trong đường dẫn |
| `@AuthenticationPrincipal AuthUser caller` | Người dùng lấy từ JWT, do filter đặt vào (bài 3) |
| `@RequestHeader(AUTHORIZATION)` | Lấy nguyên token để chuyển tiếp khi gọi service khác |
| `@ResponseStatus(HttpStatus.CREATED)` | Trả 201 thay vì 200 (tạo lớp), hay 204 (xóa) |

## 4. DTO và kiểm tra dữ liệu

DTO (Data Transfer Object) là hình dạng JSON đi vào và đi ra, tách khỏi entity để thay đổi bảng không làm đổi API. Dự án dùng **record** của Java:

```java
public record ClassRequest(@NotBlank @Size(max = 255) String name, @Size(max = 2000) String description) {}
```

Gửi `{"name": ""}` sẽ nhận 400 với thông báo `"name: must not be blank"` mà không phải viết dòng `if` nào: `GlobalExceptionHandler` bắt `MethodArgumentNotValidException` và lấy lỗi đầu tiên.

## 5. Service: quy tắc nghiệp vụ

**Danh sách lớp theo vai trò**: cùng một API `GET /classes`, mỗi vai trò thấy một danh sách khác:

```java
case "TEACHER" -> classes.findByTeacherIdOrderByCreatedAtDesc(caller.id());
case "STUDENT" -> classes.findJoinedBy(caller.id());
default -> classes.findAllByOrderByCreatedAtDesc();   // ADMIN
```

**Tham gia lớp**: mã được cắt khoảng trắng và viết hoa, nên không phân biệt hoa thường:

```java
Classroom classroom = classes.findByCode(code.trim().toUpperCase(Locale.ROOT))
        .orElseThrow(() -> ApiException.notFound("Class code not found"));
if (members.existsByClassIdAndStudentId(classroom.getId(), student.id())) {
    throw ApiException.conflict("You already joined this class");
}
members.save(new ClassMember(classroom.getId(), student.id()));
```

**Sinh mã lớp** (`ClassCodeGenerator`): 6 ký tự từ bảng chữ đã bỏ các ký tự dễ nhầm `0/O`, `1/I/L`, dùng `SecureRandom`. Trùng mã đã có thì thử lại, tối đa 10 lần:

```java
static final String ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789";
```

**Ai được quản lý lớp**: `canManage` cho phép admin, hoặc giảng viên có `id` bằng `teacherId` của lớp. Sửa, xóa lớp, xem danh sách sinh viên đều đi qua đây; người khác nhận 403.

## 6. Entity và repository

```sql
-- V1__init.sql
CREATE TABLE classes (
  id BIGSERIAL PRIMARY KEY, name VARCHAR(255) NOT NULL, code VARCHAR(12) NOT NULL UNIQUE,
  description TEXT, teacher_id BIGINT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE class_students (
  class_id BIGINT NOT NULL REFERENCES classes(id) ON DELETE CASCADE, student_id BIGINT NOT NULL,
  joined_at TIMESTAMPTZ NOT NULL DEFAULT now(), PRIMARY KEY (class_id, student_id));
```

- `teacher_id`, `student_id` là id của Auth Service: **không có khóa ngoại** sang database khác (bài 9).
- Khóa chính `(class_id, student_id)` của `class_students` là lưới an toàn cuối: nếu hai request tham gia cùng lúc lọt qua kiểm tra trong code, database từ chối dòng trùng và `GlobalExceptionHandler` đổi lỗi đó thành 409.
- `ClassMember` dùng khóa ghép `ClassMember.Key(classId, studentId)`.

Repository chỉ là interface; Spring Data **tự sinh câu truy vấn từ tên phương thức**:

```java
Optional<Classroom> findByCode(String code);
boolean existsByCode(String code);
List<Classroom> findByTeacherIdOrderByCreatedAtDesc(Long teacherId);
```

Câu khó hơn thì viết JPQL bằng `@Query`, ví dụ `findJoinedBy` (các lớp sinh viên đã tham gia) và `countStudents` (đếm sinh viên của nhiều lớp trong một câu).

**Flyway và `ddl-auto: validate`**: bảng do file migration tạo, theo phiên bản `V1__`, `V2__`… Flyway ghi lại file nào đã chạy và chỉ chạy file mới. Hibernate chỉ **kiểm tra** entity có khớp bảng không (`validate`), không tự sửa bảng; lệch là service không khởi động, lỗi lộ ra ngay.

## 7. Gọi Auth Service để lấy họ tên

Class Service chỉ lưu `teacher_id`, không lưu họ tên. Khi trả danh sách lớp, nó gọi Auth Service **một lần cho cả danh sách**:

```java
try {
    UserSummary[] users = restClient.get()
            .uri(builder -> builder.path("/users/lookup").queryParam("ids", ids).build())
            .header(HttpHeaders.AUTHORIZATION, authorization)
            .retrieve()
            .body(UserSummary[].class);
    ...
} catch (RestClientException ex) {
    log.warn("auth-service did not answer the user lookup, continuing without names: {}", ex.getMessage());
    return Map.of();
}
```

- Chuyển tiếp token của người đang gọi (bài 3).
- Có timeout: 2 giây để kết nối, 5 giây để chờ trả lời. Không có timeout, một service treo sẽ kéo treo cả service gọi nó.
- Auth Service tắt thì **không báo lỗi**: lớp vẫn được trả về, chỉ thiếu họ tên (`teacherName: null`). Họ tên là phần phụ, không đáng làm hỏng cả trang. Đây gọi là **xuống cấp nhẹ nhàng** (graceful degradation).

## 8. Xử lý lỗi tập trung

Service ném `ApiException` với mã trạng thái; `GlobalExceptionHandler` (`@RestControllerAdvice`) đổi mọi lỗi thành JSON chung:

| Lỗi trong code | Mã trả về |
|---|---|
| `ApiException.notFound(...)`, `.conflict(...)`, `.badRequest(...)` | 404, 409, 400 |
| Dữ liệu không qua `@Valid` | 400 `"field: message"` |
| JSON hỏng, sai kiểu tham số | 400 `"Malformed request"` |
| Vi phạm ràng buộc database (`DataIntegrityViolationException`) | 409 |
| Lỗi xác thực / phân quyền của Spring Security | 401 / 403 |
| Mọi lỗi khác | 500 `"Internal server error"` (ghi log) |

## 9. Cấu hình

`src/main/resources/application.yml` đọc biến môi trường, có giá trị mặc định để chạy ngoài Docker:

```yaml
server:
  port: 8082
spring:
  datasource:
    url: ${SPRING_DATASOURCE_URL:jdbc:postgresql://localhost:5432/class_db}
  jpa:
    hibernate:
      ddl-auto: validate
app:
  jwt:
    jwks-url: ${JWKS_URL:http://localhost:8081/.well-known/jwks.json}
  auth-service-url: ${AUTH_SERVICE_URL:http://localhost:8081}
```

Trong Docker, `docker-compose.yml` đặt `SPRING_DATASOURCE_URL=jdbc:postgresql://postgres:5432/class_db` và `AUTH_SERVICE_URL=http://auth-service:8081`: các container gọi nhau bằng **tên service**.

## 10. Test

| File | Kiểu | Kiểm tra gì |
|---|---|---|
| `classes/ClassControllerTest` (6 test) | `@WebMvcTest`: chỉ dựng tầng web, service là mock | 401 không token; sinh viên tạo lớp bị 403; giảng viên tạo lớp được 201; tên rỗng 400; giảng viên không tham gia lớp được; sinh viên tham gia được |
| `classes/ClassServiceTest` (7 test) | Mockito, không Spring | Mã trùng thì sinh lại; mã sai 404; tham gia hai lần 409; giảng viên khác không sửa được lớp; admin xóa được; Auth tắt vẫn trả danh sách sinh viên |
| `classes/ClassCodeGeneratorTest` | `@RepeatedTest(20)` | Mã luôn dài 6 và chỉ gồm ký tự trong bảng chữ |
| `ping/PingControllerTest` (3 test) | `@WebMvcTest` | Token sai khóa bị 401 |

Token trong test được tạo bằng `TestTokens.bearer(userId, role)` với một khóa test, vì Class Service không có phần tạo token. Chạy test: xem bài 12.

## Thực hành

1. Tham gia lớp bằng mã viết thường có khoảng trắng hai đầu (`" jhaaq3 "`, đổi thành mã lớp của bạn) qua Swagger. Kết quả? Tìm dòng code làm việc đó.
2. Tắt Auth Service (`docker compose stop auth-service`). Dùng token còn hạn gọi `GET /api/classes` thẳng ở cổng 8082 (`curl http://localhost:8082/classes -H "Authorization: Bearer $TOKEN"`). `teacherName` là gì? Vì sao không lỗi? Bật lại: `docker compose start auth-service`.
3. Gửi `POST /api/classes` với `{"name": "   "}` bằng token giảng viên. Đọc thông báo lỗi, tìm annotation tạo ra nó.
4. Viết thêm một test trong `ClassServiceTest`: sinh viên không có trong lớp gọi `get` lớp đó thì nhận 403.
5. Đọc `findJoinedBy` trong `ClassroomRepository`: viết lại câu JPQL đó bằng SQL thuần trên hai bảng `classes`, `class_students`.

## Câu hỏi ôn tập

1. Vì sao quy tắc nghiệp vụ nằm ở service, không nằm ở controller?
2. Đã kiểm tra "đã tham gia chưa" trong code, sao còn cần khóa chính ở database?
3. `ddl-auto: validate` khác `update` thế nào? Vì sao dự án chọn `validate`?
4. Auth Service tắt: danh sách lớp vẫn trả về nhưng thiếu họ tên. Khi nào cách này hợp lý, khi nào nên báo lỗi luôn?
