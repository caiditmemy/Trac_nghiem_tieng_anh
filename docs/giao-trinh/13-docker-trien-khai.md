# Bài 13. Docker và triển khai

## Mục tiêu

- Đọc được Dockerfile của từng loại thành phần và hiểu vì sao viết như vậy.
- Đọc được `docker-compose.yml`: cổng, biến môi trường, healthcheck, thứ tự khởi động, volume.
- Hiểu `scripts/deploy.py` làm gì ở mỗi lệnh và vì sao viết bằng Python.
- Biết các thao tác vận hành hằng ngày và khác biệt khi lên môi trường thật.

## Đọc code

1. [`docker-compose.yml`](../../docker-compose.yml)
2. [`services/auth-service/Dockerfile`](../../services/auth-service/Dockerfile), [`services/learning-service/Dockerfile`](../../services/learning-service/Dockerfile), [`web/Dockerfile`](../../web/Dockerfile), [`web/nginx.conf`](../../web/nginx.conf)
3. [`.env.example`](../../.env.example)
4. [`scripts/deploy.py`](../../scripts/deploy.py), [`Makefile`](../../Makefile), [`scripts/install.cmd`](../../scripts/install.cmd)

## 1. Image, container, Compose

- **Image**: bản đóng gói một thành phần cùng mọi thứ nó cần để chạy (Java, thư viện, file jar). Build một lần, chạy ở đâu cũng giống nhau.
- **Container**: một image đang chạy. Mỗi service của NamBeDe là một container.
- **Docker Compose**: mô tả cả hệ thống (7 container, mạng, volume) trong một file, bật tắt bằng một lệnh.

Nhờ Docker, máy học viên không cần cài Java, Maven, Python hay Node để chạy hệ thống.

## 2. Dockerfile của service Spring Boot

```dockerfile
# syntax=docker/dockerfile:1.7
FROM eclipse-temurin:17-jdk-noble AS build
WORKDIR /workspace
COPY mvnw pom.xml ./
COPY .mvn .mvn
RUN --mount=type=cache,target=/root/.m2,sharing=locked ./mvnw -q -B -ntp dependency:go-offline
COPY src src
ARG SKIP_TESTS=false
RUN --mount=type=cache,target=/root/.m2,sharing=locked \
    ./mvnw -q -B -ntp package -DskipTests=${SKIP_TESTS} && cp target/*.jar /app.jar

FROM eclipse-temurin:17-jre-noble
WORKDIR /app
COPY --from=build /app.jar app.jar
EXPOSE 8081
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=75", "-jar", "/app/app.jar"]
```

- **Hai bước (multi-stage)**: bước `build` dùng JDK và Maven để biên dịch; image cuối chỉ có JRE và file jar, nhỏ hơn nhiều và không chứa công cụ build.
- **Chép `pom.xml` trước, `src` sau**: Docker lưu kết quả từng bước (layer). Sửa code mà không đổi thư viện thì bước tải thư viện được dùng lại, build nhanh.
- **`--mount=type=cache`**: thư mục `.m2` (thư viện Maven) được giữ giữa các lần build.
- **Test chạy trong lúc build** (`SKIP_TESTS=false`): test hỏng thì không có image. Đặt `SKIP_TESTS=true` trong `.env` để build nhanh khi cần.
- `-XX:MaxRAMPercentage=75`: Java dùng tối đa 75% bộ nhớ cấp cho container.

## 3. Dockerfile của service Python

```dockerfile
FROM ghcr.io/astral-sh/uv:0.12.21-python3.12-trixie-slim
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-install-project --no-dev
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-editable
...
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn learning_service.main:app --host 0.0.0.0 --port 8084"]
```

- `uv` cài đúng phiên bản thư viện ghi trong `uv.lock` (`--locked`), cài thư viện trước rồi mới chép code, cùng ý tưởng với `pom.xml` ở trên.
- Learning Service chạy migration (`alembic upgrade head`) rồi mới mở API; `exec` để uvicorn nhận tín hiệu dừng trực tiếp từ Docker.

## 4. Dockerfile của web

Bước 1 `node:24-alpine`: `npm ci`, `npm run build` ra thư mục `dist` (HTML, JS, CSS tĩnh). Bước 2 `nginx:stable-alpine`: chép `dist` và `nginx.conf`. Image cuối không có Node, chỉ có nginx và file tĩnh. Nginx còn chuyển `/api/` tới gateway, cho file trong `/assets/` lưu đệm 1 năm (tên file có mã băm nên đổi nội dung là đổi tên), và trả `index.html` cho mọi đường dẫn khác.

## 5. `docker-compose.yml`

| Service | Cổng | Healthcheck | Chờ |
|---|---|---|---|
| `postgres` | `${POSTGRES_PORT:-5432}` | `pg_isready -h 127.0.0.1` | |
| `auth-service`, `class-service`, `exercise-service` | 8081, 8082, 8083 | `curl /actuator/health` | postgres **healthy** |
| `rabbitmq` | 5672, console 15672 | `rabbitmq-diagnostics ping` | |
| `learning-service`, `notification-service` | 8084, 8085 | gọi `/health` (chạy `SELECT 1`) | postgres **healthy** |
| `gateway` | 8000 | gọi `/api/health` | 5 service **started** |
| `web` | `${WEB_PORT:-80}` | `wget` trang chủ | gateway **started** |

- `${POSTGRES_PORT:-5432}`: lấy từ `.env`, không có thì dùng 5432.
- Không còn biến bí mật bắt buộc nào: Auth Service tự tạo khóa ký token và lưu trong `auth_db`; các service khác chỉ cần `JWKS_URL` để lấy khóa công khai. Trước Phase 12, `JWT_SECRET` dùng cú pháp `${JWT_SECRET:?...}`: thiếu là Compose dừng ngay và báo lỗi, thay vì chạy với khóa rỗng.
- `restart: unless-stopped`: container tự chạy lại khi bị lỗi hay khi khởi động lại Docker, trừ khi chính bạn đã `stop`.
- Volume `pgdata` giữ dữ liệu PostgreSQL giữa các lần bật tắt; `down -v` mới xóa.
- Thư mục `infra/postgres/init` được gắn vào `/docker-entrypoint-initdb.d`: PostgreSQL chạy các file SQL trong đó khi khởi tạo lần đầu.
- Mọi container nằm chung mạng `nambede_default` và gọi nhau bằng tên service.
- Cổng của từng service, PostgreSQL và RabbitMQ chỉ mở trên `127.0.0.1` (`"127.0.0.1:8081:8081"`): máy mình gọi thẳng được để học, máy khác trong mạng chỉ vào được gateway và web.
- Không service nào `depends_on` RabbitMQ: bên gửi giữ sự kiện trong bảng outbox, bên nhận tự kết nối lại, nên RabbitMQ khởi động sau cũng không sao.

**Healthcheck và `--wait`**: container "running" chưa chắc đã sẵn sàng (Spring Boot mất vài chục giây để khởi động). Healthcheck cho Docker biết lúc nào thực sự sẵn sàng; `docker compose up --wait` chờ tới khi mọi container healthy mới trả về, nên nạp dữ liệu demo ngay sau đó không bị lỗi.

## 6. `.env`

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `POSTGRES_USER`, `POSTGRES_PASSWORD` | `nambede` | Tài khoản PostgreSQL |
| `POSTGRES_PORT` | `5432` | Cổng PostgreSQL trên máy |
| `RABBITMQ_USER`, `RABBITMQ_PASSWORD` | `nambede` | Tài khoản RabbitMQ |
| `JWT_EXPIRATION_MINUTES` | `1440` | Token sống bao lâu |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | `admin@nambede.local`, `Admin@123` | Admin đầu tiên, chỉ dùng khi tạo lần đầu |
| `WEB_PORT` | `80` | Cổng web |
| `CORS_ORIGINS` | | Địa chỉ được gọi gateway từ trình duyệt khác cổng |
| `SKIP_TESTS` | `false` | Bỏ test khi build image Java |

`.env` không bao giờ được commit (`.gitignore`); `.env.example` là bản mẫu không có bí mật thật.

## 7. `scripts/deploy.py`

Một script Python chỉ dùng thư viện chuẩn, chạy được trên Windows, macOS, Linux. `Makefile` là lối tắt cho macOS và Linux; trên Windows gọi `py scripts\deploy.py <lệnh>`.

| Lệnh | Làm gì |
|---|---|
| `install` | Dò từng công cụ, thiếu thì cài bằng trình cài gói của hệ điều hành; `--dry-run` để xem trước |
| `env` | Tạo `.env` từ `.env.example` nếu chưa có |
| `status` | Kiểm tra máy đã đủ để deploy chưa (✓ / ! / ✗), rồi in tình trạng container, dữ liệu, máy ảo, app |
| (không có lệnh) | Toàn bộ: kiểm tra, dựng hệ thống, dữ liệu demo, app Android |
| `backend`, `seed`, `android` | Từng phần riêng |
| `smoke` | Tự kiểm tra app trên máy ảo |
| `stop` | Dừng container, giữ dữ liệu |

Ba ý thiết kế đáng học:

1. **Kiểm tra trước, làm sau**: mọi lệnh deploy chạy `preflight()` trước. Còn mục ✗ (thiếu Docker, cổng bị chiếm, thiếu máy ảo…) thì dừng và chưa thay đổi gì, kèm cách sửa từng mục. Không để hệ thống dựng dở dang.
2. **Chạy lại bao nhiêu lần cũng được** (idempotent): `.env` có rồi thì giữ; image không đổi thì Docker dùng lại; dữ liệu demo đã có thì bỏ qua.
3. **Một nguồn cho mọi hệ điều hành**: logic nằm ở một file Python. Phần không viết bằng Python duy nhất là `install.cmd`, vì nó phải cài chính Python cho Windows.

## 8. Vận hành hằng ngày

| Việc | Lệnh |
|---|---|
| Xem tình trạng | `make status` hoặc `docker compose ps` |
| Xem log một service | `docker compose logs -f --tail=100 exercise-service` |
| Build lại một service sau khi sửa code | `docker compose up -d --build exercise-service` |
| Khởi động lại một service | `docker compose restart class-service` |
| Vào trong container | `docker compose exec gateway sh` |
| Xem dung lượng image | `docker images | grep nambede` |
| Xóa sạch dữ liệu | `docker compose down -v` rồi `make deploy` |

## 9. Lên môi trường thật thì khác gì

| Lúc học | Môi trường thật |
|---|---|
| HTTP, `nambede.dev.localhost` | HTTPS với chứng chỉ, tên miền thật |
| `.env` trên máy | Kho bí mật (secret manager), khóa đổi định kỳ |
| Một máy chủ PostgreSQL, volume trên máy | Database có sao lưu, có bản sao dự phòng |
| `docker compose up --build` trên máy | CI build image một lần, đẩy lên kho image (registry), máy chủ kéo về chạy |
| Một bản mỗi service | Nhiều bản phía sau bộ cân bằng tải, gateway cũng vậy |
| Đọc log bằng `docker compose logs`, lần theo một request bằng `X-Request-ID` | Gom log, đo số liệu, cảnh báo tập trung; distributed tracing (OpenTelemetry) |
| Cổng của từng service và PostgreSQL mở trên `127.0.0.1` để quan sát (máy khác trong mạng không vào được) | Chỉ mở cổng của web và gateway |

## Thực hành

1. Chạy `docker images | grep nambede`. So dung lượng image của một service Java với image `eclipse-temurin:17-jdk-noble`. Vì sao image service nhỏ hơn?
2. Sửa một dòng mô tả trong `ClassController` (ví dụ `@Operation(summary = ...)`), chạy `docker compose up -d --build class-service` hai lần liên tiếp. Lần thứ hai nhanh hơn bao nhiêu, nhờ đâu?
3. Chạy `docker compose config | grep -B2 -A2 JWKS_URL`. Những service nào có biến này, service nào không? Vì sao Auth Service không cần, và vì sao không service nào cần bí mật để kiểm tra token?
4. Đọc hàm `readiness()` trong `deploy.py`. Thêm một mục kiểm tra mới: ổ đĩa còn dưới 5 GB thì cảnh báo **!** (gợi ý: `shutil.disk_usage`).
5. Mở `docker-compose.yml`, đổi healthcheck của `class-service` thành gọi một đường dẫn không tồn tại. `make deploy` dừng ở đâu, báo gì? Hoàn tác.

## Câu hỏi ôn tập

1. Vì sao Dockerfile chép `pom.xml` (hay `uv.lock`) trước, code sau?
2. Image nhiều bước (multi-stage) được lợi gì?
3. Healthcheck khác "container đang chạy" thế nào? `--wait` dùng nó ra sao?
4. `${WEB_PORT:-80}` nghĩa là gì? Khi nào nên dùng `${...:?...}` thay vào đó (trước Phase 12, `JWT_SECRET` dùng cú pháp này)?
5. Nêu ba việc phải làm thêm khi đưa NamBeDe lên một máy chủ thật.
