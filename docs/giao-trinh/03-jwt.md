# Bài 3. Xác thực bằng JWT trên nhiều service

## Mục tiêu

- Đọc được nội dung một JWT, biết mỗi phần dùng để làm gì.
- Biết Auth Service tạo token thế nào, gateway và từng service kiểm tra token thế nào.
- Hiểu chữ ký bất đối xứng RS256 và JWKS: chỉ một nơi ký được token, mọi nơi khác kiểm tra bằng khóa công khai.
- Phân biệt xác thực (bạn là ai) và phân quyền (bạn được làm gì), thấy quyền được kiểm tra ở những tầng nào.
- Hiểu điểm yếu của JWT không trạng thái (token đã phát thì vẫn dùng được tới khi hết hạn) và cách NamBeDe thu hồi phiên bằng `token_version`.

## Đọc code

1. [`auth-service/.../auth/AuthService.java`](../../services/auth-service/src/main/java/vn/edu/qnu/st/nambede/auth/auth/AuthService.java): đăng nhập, đăng ký.
2. [`auth-service/.../jwt/JwtService.java`](../../services/auth-service/src/main/java/vn/edu/qnu/st/nambede/auth/jwt/JwtService.java): tạo và kiểm tra token; `JwtKeys.java`, `JwtKeysConfig.java`, `JwksController.java`: cặp khóa RSA và khóa công khai cho các service khác.
3. [`auth-service/.../security/JwtAuthenticationFilter.java`](../../services/auth-service/src/main/java/vn/edu/qnu/st/nambede/auth/security/JwtAuthenticationFilter.java) và [`config/SecurityConfig.java`](../../services/auth-service/src/main/java/vn/edu/qnu/st/nambede/auth/config/SecurityConfig.java): Spring Security đọc token, quy tắc theo vai trò.
4. [`gateway/src/gateway/security.py`](../../services/gateway/src/gateway/security.py), `jwks.py`, `sessions.py` và [`learning-service/.../security.py`](../../services/learning-service/src/learning_service/security.py): phía Python kiểm tra cùng token đó, gateway hỏi thêm phiên còn mở không.

## 1. JWT là gì

JWT (JSON Web Token) là một chuỗi gồm 3 phần cách nhau bởi dấu chấm: `header.payload.chữ ký`. Hai phần đầu là JSON được mã hóa base64url, **ai cũng đọc được**; phần thứ ba là chữ ký, chỉ ai có khóa riêng (private key) mới tạo ra được.

```text
eyJraWQiOiJ3UjNz... . eyJpc3MiOiJuYW1iZWRlLWF1dGgiLCJzdWIiOiIyIiwiZW1haWwiOiJzdHVkZW50... . Ys0f1V9tq3Bn...
      header                                 payload                                           chữ ký
```

Header cho biết cách ký: `{"kid": "wR3s...", "alg": "RS256"}`. `alg` là thuật toán, `kid` (key id) là mã của khóa đã ký, để nơi kiểm tra biết dùng khóa công khai nào.

Payload của token sinh viên trong NamBeDe:

```json
{
  "iss": "nambede-auth",
  "sub": "2",
  "email": "student1@nambede.local",
  "name": "Nguyễn Văn A",
  "role": "STUDENT",
  "ver": 0,
  "iat": 1790841600,
  "exp": 1790928000
}
```

| Claim | Ý nghĩa |
|---|---|
| `iss` | Ai phát token: luôn là `nambede-auth`; nơi kiểm tra từ chối token có `iss` khác |
| `sub` | Id người dùng, **ở dạng chuỗi** (thư viện PyJWT bên Python từ chối `sub` là số) |
| `email`, `name`, `role` | Thông tin để các service khỏi phải hỏi lại Auth Service |
| `ver` | Phiên bản phiên đăng nhập của người dùng lúc phát token (mục 6) |
| `iat`, `exp` | Thời điểm phát và hết hạn (giây). Mặc định sống 24 giờ: `JWT_EXPIRATION_MINUTES=1440` |

Vì payload ai cũng đọc được, **không bao giờ đặt mật khẩu hay bí mật vào JWT**. Chữ ký chỉ bảo đảm payload **không bị sửa**, không giấu nội dung.

## 2. Đăng nhập: Auth Service phát token

```mermaid
sequenceDiagram
    participant C as Web / App
    participant G as Gateway
    participant A as Auth Service
    participant DB as auth_db
    C->>G: POST /api/auth/login {email, password}
    G->>A: POST /auth/login (không cần token)
    A->>DB: tìm user theo email (đã chuẩn hóa chữ thường)
    A->>A: so mật khẩu với bcrypt hash, tài khoản bị khóa thì 403
    A->>A: JwtService.issue(...) ký RS256 bằng khóa riêng của Auth Service
    A-->>C: {accessToken, tokenType: "Bearer", expiresIn: 86400, user}
```

Đoạn tạo token trong `JwtService.issue`:

```java
return Jwts.builder()
        .header().keyId(keys.signingKid()).and()
        .issuer(properties.issuer())
        // "sub" must be a string: PyJWT (gateway, learning-service) rejects a numeric subject
        .subject(String.valueOf(userId))
        .claim("email", email)
        .claim("name", fullName)
        .claim("role", role.name())
        .claim("ver", tokenVersion)
        .issuedAt(Date.from(now))
        .expiration(Date.from(now.plus(Duration.ofMinutes(properties.expirationMinutes()))))
        .signWith(keys.signingKey(), Jwts.SIG.RS256)
        .compact();
```

Vài chi tiết đáng chú ý trong `AuthService` và `UserService`:

- Email được cắt khoảng trắng và đổi về chữ thường trước khi tìm hay lưu.
- Sai email và sai mật khẩu trả **cùng một lỗi** 401 `"Invalid email or password"`: không cho kẻ dò biết email nào có tồn tại.
- Mật khẩu lưu dạng **bcrypt hash** trong cột `password_hash`, không bao giờ lưu mật khẩu thật.
- Đăng ký luôn tạo **STUDENT**: body đăng ký không có trường vai trò. Giảng viên và admin do admin tạo bằng `POST /users`.
- Admin đầu tiên do `AdminSeeder` tạo khi service khởi động, lấy từ `ADMIN_EMAIL`, `ADMIN_PASSWORD`.

## 3. Một nơi ký, nhiều nơi kiểm tra: RS256 và JWKS

Trước Phase 12, NamBeDe dùng **HS256**: một khóa bí mật chung `JWT_SECRET` vừa để ký vừa để kiểm tra, và gateway cùng mọi service đều giữ khóa đó. Nghĩa là **service nào cũng tự tạo được token**, kể cả token admin: chỉ cần lộ một service (hay file `.env`) là lộ tất cả.

Từ Phase 12 dùng **RS256**, chữ ký bất đối xứng với một cặp khóa RSA:

- **Khóa riêng** (private key) để **ký**. Chỉ Auth Service có. Cặp khóa được tạo ở lần chạy đầu và lưu trong bảng `signing_keys` của `auth_db` (`JwtKeysConfig`), nên không cần cấu hình gì; khởi động lại vẫn dùng khóa cũ, token cũ vẫn hợp lệ.
- **Khóa công khai** (public key) để **kiểm tra**. Ai cũng được biết, Auth Service công bố ở `GET /.well-known/jwks.json` dưới dạng **JWK Set** (JSON Web Key Set):

```json
{"keys": [{"kty": "RSA", "use": "sig", "alg": "RS256", "kid": "wR3s0Qd8y5Zx1kLm",
           "n": "u1Sx...(256 byte của modulus, base64url)", "e": "AQAB"}]}
```

```mermaid
flowchart LR
    auth["Auth Service<br/>khóa riêng: KÝ token"] -- "/.well-known/jwks.json<br/>khóa công khai" --> gw["Gateway"]
    auth -- "khóa công khai" --> svc["Class, Exercise,<br/>Learning, Notification"]
    gw -. "kiểm tra chữ ký<br/>không tạo được token" .- svc
```

Gateway và các service đọc JWK Set **một lần** rồi giữ trong bộ nhớ (`jwks.py` bên Python, `JwksPublicKeys` bên Java), nên kiểm tra token vẫn không cần gọi ai. Gặp một `kid` lạ (Auth Service vừa đổi khóa) thì đọc lại, nhưng tối đa 10 giây một lần, để token bịa với `kid` ngẫu nhiên không làm ngập Auth Service. Auth Service không trả lời được mà chưa có khóa nào trong bộ nhớ thì trả **502**, không phải 401: token có thể vẫn đúng, và 401 sẽ làm web, app đăng xuất người dùng oan.

Một lỗi kinh điển cần tránh khi đổi sang RS256 là **nhầm thuật toán** (algorithm confusion): kẻ xấu ký HS256 với khóa công khai (ai cũng có) làm "bí mật", rồi đặt `kid` của Auth Service. Nơi kiểm tra nào nhận cả HS256 lẫn RS256 sẽ bị lừa. NamBeDe chỉ nhận RS256 (`algorithms=["RS256"]` bên Python; bên Java khóa RSA không dùng được cho HMAC), và có test cho đúng trường hợp này (`JwtServiceTest.anHs256TokenMadeWithThePublicKeyIsRejected`).

Ba service Spring Boot có **bản sao riêng** của các lớp bảo mật (`jwt/`, `security/`). Class và Exercise Service chỉ có phần **kiểm tra** với khóa công khai, không có phần tạo token, và giờ cũng không có cách nào tạo được. Chép code thay vì làm thư viện chung là có chủ đích: mỗi service build và triển khai độc lập.

## 4. Kiểm tra token ở từng tầng

```mermaid
flowchart LR
    req["Request + Bearer token"] --> gw["Gateway<br/>PyJWT: chữ ký RS256, iss, exp, role<br/>+ phiên còn mở (mục 6)"]
    gw -->|"chuyển tiếp nguyên token"| svc["Service<br/>kiểm tra lại token"]
    svc --> rule["Quy tắc vai trò<br/>SecurityConfig / require_role"]
    rule --> biz["Quy tắc nghiệp vụ<br/>chỉ giảng viên của lớp này..."]
```

### Gateway (Python)

```python
key = public_keys().find(jwt.get_unverified_header(token).get("kid"))  # from the JWK Set, kept in memory
...
claims = jwt.decode(
    token,
    key,
    algorithms=["RS256"],
    issuer=settings.jwt_issuer,
    options={"require": ["exp", "sub", "iss"]},
)
...
refusal = sessions.refusal(settings, str(claims["sub"]), int(claims.get("ver", 0)), token)
```

Gateway chỉ kiểm tra token **hợp lệ** cho các tiền tố cần đăng nhập (mọi tiền tố trừ `/api/auth`). Gateway **không** kiểm tra vai trò cho request chuyển tiếp: việc đó thuộc về service, nơi hiểu nghiệp vụ.

### Service Spring Boot

`JwtAuthenticationFilter` chạy trước mọi controller:

```java
String header = request.getHeader(HttpHeaders.AUTHORIZATION);
if (header == null || !header.startsWith(BEARER_PREFIX)) {
    chain.doFilter(request, response);   // không có token: đi tiếp như khách, quy tắc bên dưới quyết định
    return;
}
try {
    user = jwtService.verify(header.substring(BEARER_PREFIX.length()).trim());
} catch (JwtException | IllegalArgumentException ex) {
    errors.commence(request, response, new BadCredentialsException("Invalid or expired token", ex));
    return;
} catch (KeysUnavailableException ex) {
    // 502, not 401: the token may be fine, and a 401 would sign the user out of the web and the app
    errors.fail(request, response, new ApiException(HttpStatus.BAD_GATEWAY, ex.getMessage()));
    return;
}
context.setAuthentication(UsernamePasswordAuthenticationToken.authenticated(user, null, user.authorities()));
```

Người dùng trở thành `AuthUser(id, email, role)` với quyền `ROLE_<role>`, rồi `SecurityConfig` áp quy tắc theo đường dẫn. Của Auth Service:

```java
.requestMatchers("/auth/**", "/actuator/health", "/actuator/health/**", "/error").permitAll()
.requestMatchers(HttpMethod.GET, "/users/me", "/users/*", "/users/*/account-type").authenticated()
.requestMatchers(HttpMethod.PUT, "/users/me", "/users/me/password").authenticated()
.requestMatchers("/users", "/users/**").hasRole("ADMIN")
.anyRequest().authenticated()
```

Thứ tự quan trọng: quy tắc nào khớp trước thì thắng. `GET /users/me` khớp dòng thứ hai nên ai đăng nhập cũng xem được; `GET /users` (danh sách) không khớp `/users/*` nên rơi xuống dòng ADMIN.

Lỗi 401, 403 của Spring Security mặc định là trang HTML. `JsonAuthErrors` chuyển chúng sang `GlobalExceptionHandler`, nhờ vậy client luôn nhận JSON cùng dạng với mọi lỗi khác.

### Service FastAPI

```python
def require_role(*roles: str):
    def dependency(user: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
        if user.role not in roles:
            raise ApiError(403, "You do not have permission to perform this action")
        return user
    return dependency

SignedIn = Annotated[CurrentUser, Depends(get_current_user)]
Staff = Annotated[CurrentUser, Depends(require_role("TEACHER", "ADMIN"))]
Student = Annotated[CurrentUser, Depends(require_role("STUDENT"))]
```

Một route chỉ cần khai báo tham số `user: Staff` là chỉ giảng viên và admin gọi được. Đây là **dependency injection** của FastAPI: framework tự chạy `get_current_user`, rồi `require_role`, trước khi vào hàm xử lý.

### Quyền theo nghiệp vụ

Vai trò chưa đủ. "Giảng viên" không có nghĩa là sửa được mọi lớp: chỉ **giảng viên của lớp đó** hoặc admin. Loại quy tắc này nằm trong tầng service, ví dụ `ClassService.canManage` hay `ensure_can_edit` của Learning Service (chỉ người soạn câu hỏi hoặc admin được sửa).

## 5. Gọi service khác thay người dùng

Khi Exercise Service cần hỏi Class Service "sinh viên 2 có trong lớp 1 không", nó gửi **chính token của sinh viên** trong header `Authorization`. Class Service kiểm tra token như mọi request khác và thấy đây là sinh viên 2 hỏi về chính mình, nên cho phép. Không có "tài khoản hệ thống" nào có quyền vượt mức: service gọi service vẫn bị giới hạn đúng bằng quyền của người dùng đang thao tác.

## 6. Thu hồi phiên: `token_version`

JWT là **không trạng thái**: nơi kiểm tra chỉ cần chữ ký, không hỏi database. Cái giá là token đã phát thì vẫn dùng được tới khi hết hạn (24 giờ), kể cả khi admin vừa **khóa** tài khoản hay **đổi vai trò** (token cũ vẫn ghi vai trò cũ). Có ba cách hay gặp:

| Cách | Mỗi request gọi Auth Service? | Auth Service tắt thì |
|---|---|---|
| Token sống ngắn (5 đến 15 phút) kèm refresh token | Không; chỉ khi làm mới token | Hết hạn token là phải đăng nhập lại; web và app phải làm thêm phần làm mới token |
| Danh sách token bị thu hồi | Có, hoặc phải đồng bộ danh sách tới mọi nơi | Tùy cách chọn |
| **Phiên bản phiên** trong token (NamBeDe) | Mỗi người dùng khoảng 10 giây một lần | Cho qua theo chữ ký (xem dưới) |

NamBeDe chọn cách thứ ba:

- Bảng `users` có cột `token_version`, token mang claim `ver` là giá trị lúc phát.
- Admin khóa tài khoản hoặc đổi vai trò thì `UserService` gọi `user.endSessions()`: `token_version` tăng 1, mọi token đã phát thành "phiên cũ". Đổi gói FREE / VIP thì không, vì gói không nằm trong token.
- Auth Service có `GET /auth/session`: token còn tốt (chữ ký đúng, người dùng còn tồn tại, không bị khóa, `ver` bằng `token_version` hiện tại) thì 204, không thì 401 kèm lý do: `"Account is locked"`, `"Session ended, sign in again"`, `"This account no longer exists"`.
- **Gateway** hỏi `GET /auth/session` cho mỗi request có token, nhưng giữ câu trả lời "còn mở" **10 giây** cho mỗi cặp (người dùng, `ver`) (`sessions.py`). Vậy khóa tài khoản có hiệu lực trong vòng 10 giây, và Auth Service chỉ nhận khoảng một lời gọi mỗi 10 giây cho mỗi người đang dùng, không phải mỗi request.
- Auth Service **không trả lời** được thì gateway cho request đi qua theo chữ ký và ghi cảnh báo. Đây là lựa chọn ưu tiên **sẵn sàng**: chặn hết thì cả hệ thống dừng theo một service, trong khi lúc đó cũng không ai đăng nhập mới được. Cái giá: trong lúc Auth Service tắt, khóa tài khoản chưa có hiệu lực.
- Chỉ gateway kiểm tra phiên; các service phía sau chỉ kiểm tra chữ ký. Client không gọi thẳng được service (cổng chỉ mở trên `127.0.0.1`), nên cửa vào duy nhất đã được chặn.
- Web và app vốn đăng xuất khi gặp 401, nên người bị khóa được đưa về trang đăng nhập ngay ở thao tác kế tiếp.

## Thực hành

1. Đăng nhập lấy token (bài 2), giải mã payload bằng Python:

   ```bash
   python3 -c "import sys,base64,json; p=sys.argv[1].split('.')[1]; print(json.dumps(json.loads(base64.urlsafe_b64decode(p+'='*(-len(p)%4))), indent=2, ensure_ascii=False))" "$TOKEN"
   ```

   Đổi `exp` ra ngày giờ: `python3 -c "import datetime; print(datetime.datetime.fromtimestamp(<exp>))"`.
2. Sửa một ký tự ở phần payload của token rồi gọi `GET /api/users/me`. Ai trả lỗi: gateway hay Auth Service? Gọi thẳng `http://localhost:8081/users/me` với token đó thì sao?
3. **Thí nghiệm thu hồi**: lấy token của `student4`, gọi `GET /api/classes` vài lần. Đăng nhập admin trên web, khóa `student4`. Gọi lại bằng token cũ mỗi giây một lần: sau bao lâu thì bị 401, thông báo là gì? Vì sao không phải ngay lập tức (đọc `sessions.py`)? Mở khóa, đăng nhập lại `student4`: token mới có `ver` bằng mấy?
4. **Thử giả token admin**: xem khóa công khai `curl -s http://localhost:8081/.well-known/jwks.json`, chép `kid`. Tự tạo một cặp khóa RSA và ký một token admin với `kid` đó, bằng PyJWT có sẵn trong container gateway:

   ```bash
   docker compose exec gateway python -c "import jwt,time; from cryptography.hazmat.primitives.asymmetric import rsa; k=rsa.generate_private_key(public_exponent=65537,key_size=2048); print(jwt.encode({'iss':'nambede-auth','sub':'1','role':'ADMIN','exp':int(time.time())+600}, k, algorithm='RS256', headers={'kid':'<kid>'}))"
   ```

   Gọi `GET /api/users` bằng token này. Vì sao bị từ chối dù `kid` đúng? Trước Phase 12, có `JWT_SECRET` trong container nào là làm được điều này.
5. Trong `SecurityConfig` của Auth Service, nếu đảo dòng `hasRole("ADMIN")` lên trước dòng `GET /users/me`, điều gì xảy ra với sinh viên? Đoán trước, rồi thử (build lại `auth-service`) và hoàn tác.

## Câu hỏi ôn tập

1. Vì sao payload JWT ai cũng đọc được mà kẻ xấu vẫn không tự nâng mình lên ADMIN được? Với RS256, ai giữ thứ gì?
2. Gateway đã kiểm tra token, vì sao service còn kiểm tra lại?
3. Kể 3 tầng kiểm tra quyền trong NamBeDe, mỗi tầng một ví dụ.
4. Vì sao đăng nhập sai email và sai mật khẩu nên trả cùng một thông báo?
5. Khóa tài khoản trong NamBeDe có hiệu lực sau tối đa bao lâu? Muốn ngay lập tức thì đổi gì, và mất gì?
6. Vì sao không lấy được khóa công khai thì trả 502, còn khóa lạ thì trả 401?
