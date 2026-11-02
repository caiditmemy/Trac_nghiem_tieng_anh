# Sprint 1: Nền tảng và xác thực

| | |
|---|---|
| Thời gian | 2 tuần (10 ngày làm việc) |
| Nhóm | Nam (Team lead / Scrum Master, đồng thời lập trình), Tùng, Tấn |
| Nhánh | `sprint-1` |
| Lộ trình | [`ROADMAP.md`](ROADMAP.md) |

## Ai làm trang nào

Sprint 1 chia việc theo hai nhóm. **Nam (team lead) giữ toàn bộ backend**: toàn bộ Auth Service, Gateway, hạ tầng, CI, cộng các trang Admin, tích hợp và review. **Tùng và Tấn làm frontend, test và tài liệu**: mỗi người giữ khu vực trang của một vai trò (Giáo viên, Sinh viên) cùng các phần chung của web; hai bạn không viết code Auth Service mà làm việc với API Auth Service qua dữ liệu giả (mock) cho đến khi API của Nam sẵn sàng. Vì Nam gánh backend và còn làm đầu mối Scrum nên giờ của Nam cao nhất (53 giờ), Tùng và Tấn 44 giờ mỗi người.

| Thành viên | Vai trò trong nhóm | Khu vực trang | Phần chung | Giờ |
|---|---|---|---|---|
| Nam | Team lead / Scrum Master | **Admin**: `/admin`, `/admin/users`, `/admin/profile` (`AppShell` thanh bên, `AdminDashboardPage`, `UsersPage`) | **Toàn bộ Auth Service**: đăng ký / đăng nhập, BCrypt, `LoginAttempts`, RS256 + JWKS (`signing_keys`, `JwtKeys`, `JwtService`, `JwksController`), `ver` + `GET /auth/session`, API người dùng và hồ sơ (`UserController`, `UserService`), `AdminSeeder`, `GlobalExceptionHandler`, `RequestIdFilter`, `OpenApiConfig`, test và Dockerfile của service; Gateway; hạ tầng (Compose, Makefile, `.env`, `deploy.py`); CI; tích hợp, review | 53 |
| Tùng | Developer | **Giáo viên**: `/teacher`, `/teacher/profile`, `/teacher/classes`, `/teacher/exercises` (placeholder); `PortalShell` / `PortalNav` (thanh trên cùng, dùng chung với sinh viên) | Trang chung `LoginPage`, `RegisterPage`, `AuthShell`, `PasswordInput`, `ProfilePage`; khởi tạo dự án web (Vite, Tailwind, shadcn/ui, `ThemeProvider`); `ComingSoonPage` / `ComingSoonCards`; Dockerfile và `nginx.conf` của web; test component đăng nhập / đăng ký; `demo_data.py`; `docs/HUONG-DAN.md` (có ảnh chụp màn hình) | 44 |
| Tấn | Developer | **Sinh viên**: `/student`, `/student/profile`, `/student/classes`, `/student/exercises` (placeholder) | `AuthProvider`, `lib/api.ts`, `lib/roles.ts` (`roleHome`, `postLoginPath`), `HomeRedirect`, `RequireAuth` và test Vitest, `NotFoundPage`; test gateway (`pytest`); `scripts/system_test.py`; `docs/API.md`, `web/readme.md`; lint web và job `web` của CI | 44 |

## Sprint goal

> Cuối sprint, một người dùng có thể **đăng ký, đăng nhập trên web và được chuyển đến đúng trang theo vai trò** (`/admin`, `/teacher`, `/student`), gọi một API cần đăng nhập qua gateway; token được ký RS256 bởi Auth Service và gateway kiểm tra bằng khóa công khai (JWKS). Mở trang của vai trò khác thì bị đưa về trang của mình. Cả hệ thống dựng được bằng một lệnh `docker compose` và có CI.

Ngoài phạm vi sprint này (làm ở các sprint sau): lớp học, bài tập, luyện tập, từ vựng, xếp hạng, thông báo, RabbitMQ, Android. Các trang `classes`, `exercises` của giáo viên và sinh viên chỉ là placeholder "Sắp có ở Sprint 2".

## Các trang theo vai trò

| Khu vực | Đường dẫn | Bố cục | Nội dung ở Sprint 1 |
|---|---|---|---|
| Chung (công khai) | `/login`, `/register` | `AuthShell` | Đăng nhập, sinh viên tự đăng ký; sau đó chuyển theo vai trò. `/` cũng chuyển theo vai trò (chưa đăng nhập thì về `/login`) |
| Admin (`ADMIN`) | `/admin`, `/admin/users`, `/admin/profile` | `AppShell` (thanh bên) | Tổng quan có số người dùng, quản lý người dùng, hồ sơ |
| Giáo viên (`TEACHER`) | `/teacher`, `/teacher/profile`, `/teacher/classes`, `/teacher/exercises` | `PortalShell` (thanh trên) | Lời chào, vai trò, thẻ "Lớp học", "Bài tập", "Ngân hàng câu hỏi" (Sprint 2); hồ sơ; hai trang placeholder |
| Sinh viên (`STUDENT`) | `/student`, `/student/profile`, `/student/classes`, `/student/exercises` | `PortalShell` (thanh trên) | Lời chào, vai trò, thẻ "Lớp của tôi", "Bài tập cần làm" (Sprint 2), "Luyện tập / Từ vựng / Xếp hạng" (Sprint 3); hồ sơ; hai trang placeholder |

Quy tắc: mỗi khu vực được bảo vệ bằng `RequireAuth roles={[...]}`. Chưa đăng nhập thì về `/login`; đăng nhập rồi mà mở khu vực của vai trò khác thì được chuyển về trang chủ của vai trò mình (`roleHome(role)`). Sau đăng nhập, trang đã nhớ (hết phiên) chỉ được dùng lại nếu nằm trong khu vực của người dùng.

## Product backlog của sprint

Điểm story theo thang Fibonacci (1 điểm khoảng nửa ngày làm việc của một người). **Tổng 46 điểm** (5 + 3 + 8 + 8 + 8 + 5 + 3 + 3 + 3), nhóm 3 người trong 10 ngày.

| Mã | User story | Tiêu chí chấp nhận | Điểm | Người làm chính |
|---|---|---|---|---|
| US-01 | Là người dùng, tôi muốn **đăng nhập và được chuyển đến đúng trang theo vai trò** (chung) | `POST /auth/login` trả `accessToken`; sai mật khẩu 401; tài khoản khóa 403; sai 5 lần trong 5 phút thì 429 kèm `Retry-After`; trang đăng nhập hiện lỗi tiếng Việt; sau đăng nhập và ở `/`: ADMIN về `/admin`, TEACHER về `/teacher`, STUDENT về `/student` | 5 | Nam (API), Tùng (trang), Tấn (`HomeRedirect`, `AuthProvider`) |
| US-02 | Là sinh viên, tôi muốn **đăng ký** tài khoản để tự vào hệ thống | `POST /auth/register` luôn tạo `STUDENT`; email trùng 409; mật khẩu 6 ký tự đến 72 byte, băm BCrypt; đăng ký xong đăng nhập luôn và vào `/student` | 3 | Nam (API), Tùng (trang) |
| US-03 | Là hệ thống, tôi muốn token **ký RS256 và công bố JWKS** để service khác kiểm tra mà không giữ khóa bí mật | Khóa RSA tự tạo lần đầu, lưu bảng `signing_keys`; `GET /.well-known/jwks.json` trả khóa công khai; token có `kid`, `sub`, `role`, `ver`; không có `JWT_SECRET` | 8 | Nam |
| US-04 | Là hệ thống, tôi muốn **gateway xác thực** mọi request để service phía sau chỉ nhận request hợp lệ | Gateway đọc JWKS, từ chối 401 khi thiếu / sai / hết hạn; hỏi `GET /auth/session` (lưu đệm 10 giây) nên khóa tài khoản có hiệu lực ngay; 502 khi Auth Service tắt; `X-Request-ID` | 8 | Nam (code), Tấn (test `pytest`) |
| US-05 | Là nhóm phát triển, chúng tôi muốn **hạ tầng docker-compose và CI** để mọi người chạy cùng một hệ thống và phát hiện lỗi sớm | `docker compose up -d --build --wait` dựng PostgreSQL (`auth_db`), Auth Service, gateway, web, tất cả healthy; Makefile, `scripts/deploy.py`, `.env.example`; `.gitlab-ci.yml` có job `auth-service`, `gateway`, `web`, `system-test` | 8 | Nam (chính), Tùng (Dockerfile và `nginx.conf` của web), Tấn (lint và job `web` của CI) |
| US-06 | Là admin, tôi muốn **trang tổng quan và quản lý người dùng** để cấp tài khoản giáo viên và khóa tài khoản vi phạm | `/admin` có số người dùng, giáo viên, sinh viên; tài khoản admin tạo sẵn (`AdminSeeder`); `/admin/users`: tạo, khóa / mở khóa, đổi vai trò, gói FREE / VIP, xóa; khóa hay đổi vai trò thì `ver` tăng, token cũ bị từ chối; `/admin/profile` | 5 | Nam (API người dùng và trang Admin) |
| US-07 | Là giáo viên, tôi muốn **trang tổng quan và hồ sơ** của mình | `/teacher` có lời chào, vai trò, thẻ "Lớp học", "Bài tập", "Ngân hàng câu hỏi" ghi Sprint 2; `/teacher/profile` đổi họ tên, đổi mật khẩu (sai mật khẩu cũ 403, không bị đăng xuất); `/teacher/classes`, `/teacher/exercises` hiện "Sắp có ở Sprint 2"; thanh trên cùng có liên kết đúng | 3 | Tùng |
| US-08 | Là sinh viên, tôi muốn **trang tổng quan và hồ sơ** của mình | `/student` có lời chào, vai trò, thẻ "Lớp của tôi", "Bài tập cần làm" (Sprint 2), "Luyện tập / Từ vựng / Xếp hạng" (Sprint 3); `/student/profile` như trên; `/student/classes`, `/student/exercises` hiện "Sắp có ở Sprint 2" | 3 | Tấn |
| US-09 | Là người dùng, tôi muốn **bị chặn khi mở trang của vai trò khác** để mỗi vai trò chỉ thấy khu vực của mình | Chưa đăng nhập: về `/login`; STUDENT mở `/admin/users` thì về `/student`; TEACHER mở `/student` thì về `/teacher`; ADMIN mở `/teacher` thì về `/admin`; đúng vai trò thì thấy trang; có test Vitest; API vẫn trả 403 khi sinh viên gọi `GET /users` | 3 | Tấn (route guard, test), Nam (API trả 403) |
| | **Tổng** | | **46** | |

(Điểm tính theo story, mỗi story một lần; những story có nhiều người ghi chung công sức API và trang. Phần API và hạ tầng của US-01 đến US-06 đều thuộc Nam; Tùng và Tấn nhận phần giao diện, test và tài liệu của các story đó cùng US-07 đến US-09.)

## Kế hoạch theo ngày

Nam viết Auth Service trong ngày 1 đến 5, rồi chuyển sang Gateway. Trong lúc đó Tùng và Tấn dựng các trang web trên **API giả (mock)** theo đúng hợp đồng trong `docs/API.md`, rồi nối sang API thật khi Nam xong từng phần (đăng ký / đăng nhập cuối ngày 3, người dùng và hồ sơ cuối ngày 5, gateway cuối ngày 8).

| Ngày | Công việc |
|---|---|
| 1 | Sprint Planning: chốt sprint goal, chia việc (Nam backend, Tùng và Tấn frontend / test / tài liệu), thống nhất hợp đồng API đăng nhập, đăng ký, hồ sơ. Nam: khung repo, `docker-compose.yml` với PostgreSQL, dự án Spring Boot, Flyway `V1`. Tùng: dự án Vite + React, Tailwind, shadcn/ui, `ThemeProvider`. Tấn: `lib/roles.ts`, khung `lib/api.ts` và dữ liệu mock |
| 2 đến 3 | Nam: `User`, `UserRepository`, `AuthService` (đăng ký, đăng nhập, BCrypt), `LoginAttempts`, `GlobalExceptionHandler`. Tùng: `AuthShell`, `LoginPage`, `RegisterPage`, `PasswordInput` trên mock. Tấn: `lib/api.ts`, `lib/auth.ts`, `AuthProvider`, `HomeRedirect` |
| 4 đến 5 | Nam: RS256, `signing_keys`, `JwtKeys`, `JwtService`, `JwksController`, `ver`, `GET /auth/session`, `SecurityConfig`, `UserController`, `UserService`, `AdminSeeder`, `RequestIdFilter`, `OpenApiConfig`, test và Dockerfile của Auth Service. Tùng: nối `LoginPage` / `RegisterPage` với API thật, test component, `PortalShell`, `PortalNav`, `/teacher`. Tấn: `RequireAuth` theo vai trò, `NotFoundPage`, test Vitest chuyển hướng |
| 6 | Mid-sprint review: chạy thử đăng ký, đăng nhập với Auth Service thật, kiểm tra chuyển hướng ba vai trò; điều chỉnh backlog nếu trễ. Nam bắt đầu Gateway |
| 7 đến 8 | Nam: Gateway (`routes.py`, `proxy.py`, `jwks.py`, `security.py`, `sessions.py`, `requestid.py`, `docs.py`), rồi `AppShell`, `/admin`, `UsersPage` trên API thật. Tùng: `ProfilePage`, `ComingSoonPage`, `/teacher/*` placeholder, Dockerfile và `nginx.conf` của web. Tấn: `/student`, `/student/*` placeholder, test gateway (`pytest` + `respx`) ngay khi Gateway có khung, `docs/API.md`, lint web. Cuối ngày 8 web đổi từ mock sang gọi qua gateway |
| 9 | Tích hợp: `docker compose` đầy đủ, CI (Nam; Tấn lo job `web`), `scripts/system_test.py` (Tấn), `scripts/demo_data.py` và `docs/HUONG-DAN.md` kèm ảnh chụp màn hình (Tùng), `web/readme.md` (Tấn), sửa lỗi, review chéo, đăng nhập thử 3 tài khoản demo |
| 10 | Sprint Review (demo) và Retrospective |

## Phân công chi tiết

Ước lượng bằng giờ (người làm tự ước lượng ở Planning, cập nhật khi xong). **Nam gánh toàn bộ backend** (Auth Service, Gateway, hạ tầng, CI) cùng trang Admin và vai trò team lead nên có khối lượng cao nhất (53 giờ). **Tùng và Tấn làm frontend, test và tài liệu** (44 giờ mỗi người) và không có việc nào trong Auth Service; khi cần API mới, hai bạn nêu yêu cầu với Nam ở Daily Scrum.

### Nam (Team lead / Scrum Master): toàn bộ backend, trang Admin, hạ tầng

**Trang phụ trách:** `/admin`, `/admin/users`, `/admin/profile` (`AppShell`).
**User story:** US-01 (API), US-02 (API), US-03, US-04 (code), US-05, US-06, US-09 (API trả 403).

| Việc | Story | Giờ |
|---|---|---|
| Auth Service: dự án Spring Boot, Flyway `V1__init.sql`, entity `User`, `UserRepository`, `Role`, `UserStatus`, `AccountType`, README | US-01 | 3 |
| `AuthService`: đăng ký (luôn `STUDENT`), đăng nhập, BCrypt (giới hạn 72 byte), `LoginAttempts` (chặn đăng nhập sai) | US-01, US-02 | 5 |
| RS256: `SigningKey`, `signing_keys` (`V2__...sql`), `JwtKeys`, `JwtService`, `JwksController` | US-03 | 4 |
| `ver`, `GET /auth/session`, `JwtAuthenticationFilter`, `SecurityConfig` | US-03, US-06 | 3 |
| `UserController`, `UserService` (quản lý người dùng của admin, hồ sơ cá nhân), `AdminSeeder` | US-06 | 5 |
| `GlobalExceptionHandler`, `RequestIdFilter`, `OpenApiConfig`, Dockerfile của Auth Service | US-01, US-05 | 2 |
| Test Auth Service: `AuthServiceTest`, `AuthControllerTest`, `JwtServiceTest`, `LoginAttemptsTest`, `UserServiceTest`, `UserControllerTest` | US-01, US-03, US-06 | 5 |
| Gateway: `config.py`, `main.py`, `routes.py`, `proxy.py`, `errors.py`, `jwks.py`, `security.py`, `sessions.py`, `requestid.py`, `docs.py` | US-04 | 8 |
| `docker-compose.yml` (postgres, auth-service, gateway, web), `infra/postgres/init`, `.env.example` | US-05 | 3 |
| Makefile, `scripts/deploy.py`, `scripts/install.cmd` | US-05 | 2 |
| `.gitlab-ci.yml` (4 job; job `web` cùng Tấn) | US-05 | 2 |
| Admin: `AppShell`, `AppSidebar`, `Header` (breadcrumb), `ADMIN_NAV_GROUPS`, `isNavItemActive`, `buildBreadcrumbs` | US-06 | 3 |
| Admin: `AdminDashboardPage` (số người dùng), `UsersPage`, route `/admin/*` trong `App.tsx` | US-06 | 4 |
| Review code của Tùng và Tấn, tích hợp, điều phối Scrum (Planning, Daily, Review, Retro) | tất cả | 4 |
| **Tổng** | | **53** |

**Tiêu chí chấp nhận của phần Nam:** `POST /auth/register` và `/auth/login` đúng các mã 201 / 401 / 403 / 409 / 429 và `Retry-After`; `GET /.well-known/jwks.json` trả khóa RS256 và token có `kid`, `sub`, `role`, `ver`; đăng nhập admin vào `/admin`, thấy số người dùng; tạo giáo viên, khóa tài khoản thì token cũ bị từ chối trong 10 giây; sinh viên gọi `GET /users` bị 403; `./mvnw verify` và `uv run pytest` xanh; `/admin/users/4` vẫn sáng mục "Người dùng", `/admin` chỉ sáng ở đúng trang tổng quan; `docker compose up -d --build --wait` xanh; CI chạy đủ 4 job.

### Tùng (Developer): trang Giáo viên, đăng nhập / đăng ký / hồ sơ, khung web và hướng dẫn

**Trang phụ trách:** `/teacher`, `/teacher/profile`, `/teacher/classes`, `/teacher/exercises`; chung: `/login`, `/register`, `ProfilePage`.
**User story:** US-01 (trang), US-02 (trang), US-05 (Dockerfile web), US-07, US-08 (`ProfilePage` dùng chung).

| Việc | Story | Giờ |
|---|---|---|
| Khởi tạo Vite + React 19 + Tailwind + shadcn/ui, `ThemeProvider`, `index.css` | US-05 | 5 |
| Dockerfile và `nginx.conf` của web | US-05 | 2 |
| `AuthShell`, `LoginPage`, `RegisterPage`, `PasswordInput` (lỗi tiếng Việt, chuyển theo vai trò sau đăng nhập, đăng ký); dựng trên API giả, nối API thật khi Nam xong | US-01, US-02 | 7 |
| Test component (Vitest + Testing Library) cho form đăng nhập và đăng ký: kiểm tra dữ liệu, hiện lỗi 401 / 409 / 429 | US-01, US-02 | 4 |
| `ProfilePage` dùng chung cho ba vai trò (đổi họ tên, đổi mật khẩu; sai mật khẩu cũ không bị đăng xuất) | US-07, US-08 | 4 |
| `PortalShell`, `PortalNav`, `TEACHER_NAV_ITEMS`, `STUDENT_NAV_ITEMS`, `UserMenu`, `ThemeToggle` | US-07 | 5 |
| `TeacherDashboardPage`, `ComingSoonPage` / `ComingSoonCards`, placeholder `/teacher/classes`, `/teacher/exercises`, route `/teacher/*` | US-07 | 5 |
| `scripts/demo_data.py` (tài khoản giáo viên `teacher1@nambede.local`, sinh viên demo qua gateway) | US-05 | 2 |
| `docs/HUONG-DAN.md`: hướng dẫn người dùng và kịch bản demo, chụp ảnh màn hình ba vai trò | US-05 | 4 |
| Kiểm tra giao diện sáng / tối và điện thoại, sửa lỗi giao diện sau tích hợp | US-07, US-08 | 6 |
| **Tổng** | | **44** |

**Tiêu chí chấp nhận của phần Tùng:** đăng nhập `teacher1@nambede.local` thì vào `/teacher` và thấy ba thẻ Sprint 2; thanh trên cùng có Tổng quan, Lớp học, Bài tập, và chỉ "Tổng quan" sáng ở `/teacher`; `/teacher/classes` và `/teacher/exercises` hiện "Sắp có ở Sprint 2"; "Tài khoản của tôi" dẫn đến `/teacher/profile`; trang đăng nhập hiện lỗi tiếng Việt, đăng ký thành công thì vào `/student`; test component đăng nhập / đăng ký xanh; web build thành image nginx chạy được; `docs/HUONG-DAN.md` có ảnh chụp ba vai trò.

### Tấn (Developer): trang Sinh viên, phiên đăng nhập, route guard, test và tài liệu API

**Trang phụ trách:** `/student`, `/student/profile`, `/student/classes`, `/student/exercises`; chung: `AuthProvider`, `lib/api.ts`, `RequireAuth`, `HomeRedirect`, `NotFoundPage`.
**User story:** US-01 (`AuthProvider`, chuyển hướng), US-04 (test gateway), US-05 (lint, job `web`, `system_test.py`), US-08, US-09.

| Việc | Story | Giờ |
|---|---|---|
| `lib/api.ts` (gắn token, lỗi tiếng Việt, 401 thì đăng xuất), `lib/auth.ts`, `AuthProvider`; dữ liệu mock dùng chung cho đến khi API sẵn sàng | US-01 | 6 |
| `lib/roles.ts` (`roleHome`, `postLoginPath`), `HomeRedirect`, `RequireAuth roles={[...]}` (chuyển về trang chủ của vai trò), `NotFoundPage` | US-01, US-09 | 5 |
| Test Vitest: `roles.test.ts`, `navigation.test.ts`, `AuthProvider.test.tsx` (HomeRedirect, RequireAuth theo vai trò), `api.test.ts` | US-09 | 5 |
| `StudentDashboardPage`, placeholder `/student/classes`, `/student/exercises`, route `/student/*` | US-08 | 4 |
| Test gateway (`pytest` + `respx`): 401, 502, phiên, `X-Request-ID`, JWKS | US-04 | 6 |
| `scripts/system_test.py`: health, JWKS, đăng ký sinh viên (role `STUDENT`), đăng nhập, 401 / 200 / 403 | US-02, US-09 | 4 |
| `docs/API.md`: danh sách endpoint, ví dụ yêu cầu và phản hồi, dạng lỗi | US-05 | 4 |
| `web/readme.md`: cấu trúc thư mục, lệnh chạy, cách thêm trang | US-05 | 2 |
| Lint web (`npm run lint`), giúp Nam viết job `web` trong CI | US-05 | 3 |
| Kiểm thử thủ công chuyển hướng ba vai trò, ghi checklist nghiệm thu | US-09 | 3 |
| Cập nhật phần "Cách kiểm tra" trong tài liệu sprint theo kết quả chạy thật | US-05 | 2 |
| **Tổng** | | **44** |

**Tiêu chí chấp nhận của phần Tấn:** đăng ký sinh viên mới thì vào `/student` và thấy thẻ "Lớp của tôi", "Bài tập cần làm"; STUDENT mở `/admin/users` bị đưa về `/student`, TEACHER mở `/student` về `/teacher`, ADMIN mở `/teacher` về `/admin`; chưa đăng nhập về `/login`; đường dẫn lạ hiện 404 với nút về đúng trang chủ vai trò; `npm test` và `npm run lint` xanh; `uv run pytest` của gateway xanh; `python3 scripts/system_test.py` qua khi hệ thống chạy; `docs/API.md` khớp API thật.

## Definition of Done

Một story chỉ được coi là xong khi:

1. Code đã được ít nhất một thành viên khác review và merge vào nhánh `sprint-1`.
2. Test tự động của phần đó viết xong và chạy qua: `./mvnw verify` (Auth Service), `uv run pytest` (gateway), `npm test`, `npm run lint`, `npm run build` (web).
   Mỗi trang vai trò có thể mở được và chuyển hướng đúng (xem "Cách kiểm tra").
3. Chạy được trong `docker compose up -d --build --wait`, các container healthy.
4. Lỗi trả về đúng dạng `{"status", "error", "message", "path"}`; không có bí mật nào trong git.
5. Tài liệu liên quan (`docs/API.md`, README của service) được cập nhật.
6. Product Owner (giảng viên hướng dẫn) hoặc cả nhóm đã xem demo và chấp nhận tiêu chí chấp nhận của story.

## Cách chạy

### Bằng Docker Compose

```bash
cp .env.example .env
docker compose up -d --build --wait     # PostgreSQL, Auth Service, gateway, web
python3 scripts/demo_data.py            # tài khoản demo (hoặc: make seed)
```

Hoặc một lệnh: `make deploy` (macOS, Linux), `py scripts\deploy.py` (Windows).

| Địa chỉ | Dùng để |
|---|---|
| http://nambede.dev.localhost (hoặc http://localhost) | Web |
| http://localhost:8000/docs | Swagger chung qua gateway |
| http://localhost:8081/swagger-ui.html | Swagger của Auth Service |
| http://localhost:8081/.well-known/jwks.json | JWKS |

### Không dùng Docker cho các service

Cần JDK 17, `uv`, Node 24 và PostgreSQL chạy sẵn trên máy. Tạo database một lần:

```bash
psql -U postgres -c "CREATE USER nambede WITH PASSWORD 'nambede' CREATEDB;"
psql -U postgres -c "CREATE DATABASE auth_db OWNER nambede;"
```

Mỗi lệnh dưới đây chạy trong một terminal riêng:

```bash
# 1. Auth Service, cổng 8081 (mặc định kết nối localhost:5432/auth_db, user nambede / nambede)
cd services/auth-service && ./mvnw spring-boot:run

# 2. Gateway, cổng 8000 (mặc định gọi Auth Service ở localhost:8081)
cd services/gateway && uv sync && uv run uvicorn gateway.main:app --reload --port 8000

# 3. Web, cổng 5173 (gọi gateway ở localhost:8000)
cd web && npm install && npm run dev
```

Mở http://localhost:5173, đăng nhập rồi web chuyển đến `/admin`, `/teacher` hoặc `/student` tùy vai trò (Vite chuyển `/api` sang gateway ở `localhost:8000`). Cấu hình qua biến môi trường: Auth Service đọc `SPRING_DATASOURCE_URL`, `SPRING_DATASOURCE_USERNAME`, `SPRING_DATASOURCE_PASSWORD`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `JWT_EXPIRATION_MINUTES`; gateway đọc `JWKS_URL`, `AUTH_SERVICE_URL`, `CORS_ORIGINS` (từ môi trường hoặc `.env` ở thư mục gốc). Giá trị mặc định đủ để chạy như trên.

### Tài khoản demo

| Vai trò | Email | Mật khẩu |
|---|---|---|
| Quản trị viên | `admin@nambede.local` | `Admin@123` |
| Giảng viên | `teacher1@nambede.local` | `Teacher@123` |
| Sinh viên | `student1@nambede.local` | `Student@123` |

Admin có sẵn khi Auth Service khởi động lần đầu. Giảng viên và sinh viên do `python3 scripts/demo_data.py` (hoặc `make seed`) tạo qua gateway.

## Cách kiểm tra (nghiệm thu)

```bash
G=http://localhost:8000/api

# 1. Sức khỏe
curl -s $G/health                                    # {"status":"UP","service":"gateway"}

# 2. JWKS: khóa công khai RS256 (gọi thẳng Auth Service)
curl -s http://localhost:8081/.well-known/jwks.json  # {"keys":[{"kty":"RSA","use":"sig","alg":"RS256","kid":"...","n":"...","e":"AQAB"}]}

# 3. Đăng nhập
curl -s -X POST $G/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"admin@nambede.local","password":"Admin@123"}'          # có accessToken
TOKEN=$(curl -s -X POST $G/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"admin@nambede.local","password":"Admin@123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["accessToken"])')

# 4. Endpoint cần đăng nhập: không token 401, có token 200
curl -s -i $G/users/me | head -1                                        # HTTP/1.1 401
curl -s -i $G/users/me -H "Authorization: Bearer $TOKEN" | head -1      # HTTP/1.1 200

# 5. Đăng ký sinh viên rồi đăng nhập
curl -s -X POST $G/auth/register -H 'Content-Type: application/json' \
  -d '{"email":"hs1@nambede.local","password":"Student@123","fullName":"Nguyễn Văn A"}'   # 201, role STUDENT

# 6. Phân quyền: sinh viên không xem được danh sách người dùng
STOKEN=$(curl -s -X POST $G/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"hs1@nambede.local","password":"Student@123"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["accessToken"])')
curl -s -i $G/users -H "Authorization: Bearer $STOKEN" | head -1       # HTTP/1.1 403
```

### Kiểm tra trên web: chuyển hướng theo vai trò

Mở http://nambede.dev.localhost (hoặc http://localhost:5173 khi chạy `npm run dev`) và đăng nhập lần lượt ba tài khoản demo (đăng xuất giữa các lần):

| Tài khoản | Sau đăng nhập phải thấy | Thử mở trang khác vai trò |
|---|---|---|
| `admin@nambede.local` | `/admin`, thanh bên, số người dùng; `/admin/users`, `/admin/profile` mở được | `/teacher`, `/student` thì về `/admin` |
| `teacher1@nambede.local` | `/teacher`, thanh trên cùng, thẻ Lớp học, Bài tập, Ngân hàng câu hỏi (Sprint 2); `/teacher/classes`, `/teacher/exercises` hiện "Sắp có ở Sprint 2" | `/admin/users`, `/student` thì về `/teacher` |
| `student1@nambede.local` (hoặc đăng ký mới) | `/student`, thẻ Lớp của tôi, Bài tập cần làm, Luyện tập / Từ vựng / Xếp hạng; `/student/classes`, `/student/exercises` hiện "Sắp có ở Sprint 2" | `/admin/users`, `/teacher` thì về `/student` |

Ngoài ra: chưa đăng nhập mở `/admin` thì về `/login`; mở `/` đã đăng nhập thì về trang chủ của vai trò; "Tài khoản của tôi" ở menu người dùng dẫn đến `/<vai trò>/profile`.

Kiểm tra tự động toàn bộ các bước trên khi hệ thống đang chạy: `python3 scripts/system_test.py`. Test từng thành phần: `./mvnw verify` (Auth Service), `uv run pytest` (gateway), `npm test` (web).

## Sprint Review

Mẫu điền vào ngày 10.

| Mục | Nội dung |
|---|---|
| Ngày, người dự | |
| Sprint goal có đạt không | |

| Mã story | Kết quả (xong / chưa xong) | Ghi chú từ demo |
|---|---|---|
| US-01 | | |
| US-02 | | |
| US-03 | | |
| US-04 | | |
| US-05 | | |
| US-06 | | |
| US-07 | | |
| US-08 | | |
| US-09 | | |

- Điểm hoàn thành / điểm cam kết (46): …
- Góp ý của người xem demo:
- Việc đưa lại vào product backlog (và sprint dự kiến):

## Sprint Retrospective

Mẫu điền ngay sau Review, 45 phút, mỗi người nói ý kiến của mình trước khi thảo luận.

| Làm tốt, nên giữ | Chưa tốt, cần cải thiện | Thử nghiệm ở Sprint 2 |
|---|---|---|
| | | |

| Hành động | Người phụ trách | Hạn |
|---|---|---|
| | | |

Câu hỏi gợi ý: ước lượng giờ và điểm có sát thực tế không? Nam gánh toàn bộ backend (53 giờ) có thành điểm nghẽn không, và Tùng, Tấn có bị chờ API quá lâu (phải dùng mock) không? Có việc nào bị chặn vì chờ người khác (ví dụ Tấn chờ `PortalShell` của Tùng, Nam chờ `ProfilePage` dùng chung) và Daily Scrum đã phát hiện sớm chưa? Để Tùng và Tấn tự viết endpoint cho trang của mình (dưới sự review của Nam) ở sprint sau có hợp lý hơn không? Review code có làm chậm không? Hạ tầng (Compose, CI) có giúp cả nhóm chạy cùng một môi trường không?
