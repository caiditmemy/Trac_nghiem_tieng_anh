# NamBeDe Android (Kotlin, Jetpack Compose)

Ứng dụng di động cho sinh viên Trường Đại học Quy Nhơn. Ứng dụng chỉ gọi **API Gateway**, dùng cùng API và cùng JWT như trang web, không gọi thẳng service nào.

- **Đăng nhập** bằng tài khoản sinh viên. Giảng viên và quản trị viên dùng trang web. Token lưu trong SharedPreferences; hết hạn (401) thì ứng dụng quay về màn đăng nhập.
- **Tổng quan**: một lần gọi `GET /api/dashboard/student`, gateway gộp dữ liệu của Auth, Class, Exercise và Learning Service. Có danh sách lớp và tham gia lớp bằng mã.
- **Bài tập**: chia nhóm Cần làm, Đã nộp, Quá hạn. Đáp án lưu ngay khi chọn (lưu lần lượt, lần bấm cuối luôn thắng), nộp một lần, xem điểm, đáp án đúng và giải thích.
- **Luyện tập**: ngẫu nhiên hoặc theo chủ đề. Số câu theo gói tài khoản (FREE 20, VIP 50) do Learning Service hỏi Auth Service; kết quả có điểm hoạt động và chuỗi ngày học.
- **Từ vựng**: sổ từ riêng của mỗi sinh viên, dùng chung với trang web. Tìm theo từ, nghĩa hoặc ví dụ; thêm, sửa, xóa (có hỏi lại), chế độ **Che nghĩa** để tự kiểm tra (bấm vào từ để xem nghĩa).
- **Xếp hạng tuần**: top 10, hạng và điểm của mình, điểm gần đây.
- **Tài khoản** (biểu tượng ở góc phải thanh trên cùng): thông tin, đổi họ tên, đổi mật khẩu, đăng xuất. Nhập sai mật khẩu hiện tại thì chỉ báo lỗi, không bị đăng xuất.
- **Thông báo** (chuông cạnh nút Tài khoản, cùng Notification Service với chuông trên web): bài tập mới và bài sắp hết hạn mà chưa nộp, số chưa đọc trên chuông. Ứng dụng hỏi `GET /api/notifications` mỗi phút khi đang mở (ẩn app thì dừng, mở lại thì hỏi ngay). Bấm một thông báo thì đánh dấu đã đọc và mở bài tập của nó (`link` `/exercises/4` của web thành màn Làm bài tập); có nút Đọc tất cả. Notification Service tắt thì chuông vẫn hiện, chỉ không có số. Chưa có thông báo hệ thống (push) khi app đóng.
- Giao diện Material 3 màu xanh QNU, có chế độ tối, biểu tượng là huy hiệu trường.

Kotlin 2.0, Jetpack Compose, Navigation Compose, Retrofit, OkHttp, kotlinx.serialization. `minSdk 26`, `targetSdk 35`.

## Cấu trúc `app/src/main/java/vn/edu/qnu/st/nambede`

| Đường dẫn | Vai trò |
|---|---|
| `data/NamBeDeApi.kt` | Các API của gateway mà ứng dụng dùng (Retrofit) |
| `data/ApiClient.kt` | Gắn `Authorization: Bearer <JWT>`, đổi lỗi HTTP thành `ApiException`, 401 thì đăng xuất |
| `data/Models.kt`, `data/Errors.kt`, `data/SessionStore.kt` | JSON của gateway, câu lỗi tiếng Việt, lưu phiên đăng nhập |
| `AppContainer.kt` | Một `SessionStore` và một `ApiClient` cho cả ứng dụng |
| `ui/NamBeDeApp.kt`, `ui/MainScaffold.kt` | Chưa đăng nhập thì màn đăng nhập; đã đăng nhập thì 5 tab ở dưới, chuông thông báo và nút Tài khoản ở trên |
| `ui/login`, `ui/home`, `ui/exercises`, `ui/practice`, `ui/vocabulary`, `ui/ranking`, `ui/profile`, `ui/notifications` | Mỗi màn có ViewModel (gọi API) và phần `...Content` chỉ vẽ giao diện. ViewModel thông báo dùng chung cho chuông và màn Thông báo |
| `ui/common` | Đáp án, thẻ điểm, thẻ số liệu, trạng thái tải và lỗi, định dạng điểm và ngày giờ |

## Chạy

Cách nhanh nhất, ở thư mục gốc của repo: `make android` (macOS, Linux) hoặc `py scripts\deploy.py android` (Windows). Lệnh này:

1. Tìm Android SDK: biến `ANDROID_HOME`, thư mục mặc định của Android Studio, hoặc SDK của Android CLI.
2. Build APK bằng JDK 17 của máy nếu có (kể cả JDK đi kèm Android Studio), không có thì build trong Docker.
3. Mở máy ảo (chưa có máy ảo nào thì bước kiểm tra dừng lại và chỉ sang `make install`, lệnh này tạo một máy `medium_phone`).
4. Cài và mở app.

Máy chưa có gì cho Android thì chạy trước `make install` (Windows: `scripts\install.cmd`): cài JDK 17, Android CLI, các gói SDK và tạo máy ảo. Có Android CLI (lệnh `android` của Google) thì script dùng nó để mở máy ảo, cài app (chỉ gửi phần thay đổi) và đọc màn hình; không có thì dùng `emulator` và `adb` của SDK. `make deploy` làm thêm hệ thống trong Docker và dữ liệu demo trước bước này.

`make smoke` (Windows: `py scripts\deploy.py smoke`) tự kiểm tra app trên máy ảo: xóa dữ liệu app, đăng nhập bằng `student1@nambede.local`, mở Tổng quan, 4 tab còn lại và màn Tài khoản, chụp ảnh từng màn vào `app/build/smoke/`. Bước nào không thấy đúng màn hình thì dừng và lưu ảnh lúc lỗi.

- **Android Studio, máy ảo**: mở thư mục `android/` rồi bấm Run. Ứng dụng gọi gateway ở `http://10.0.2.2:8000/api/`, là `localhost:8000` của máy tính nhìn từ máy ảo.
- **Điện thoại thật** (cùng Wi-Fi với máy tính): build với địa chỉ IP của máy tính, ví dụ `./gradlew installDebug -PnambedeApiUrl=http://192.168.1.10:8000/api/`.
- Tài khoản để thử: `make seed` (hoặc `python3 scripts/demo_data.py`) ở thư mục gốc để có sẵn `student1@nambede.local` / `Student@123` cùng lớp, bài tập, điểm; hoặc tự đăng ký trên trang web.
- Làm tay bằng công cụ của SDK: `emulator -avd <tên máy ảo>` (`emulator -list-avds` để xem tên), rồi `adb install -r app/build/outputs/apk/debug/app-debug.apk` và `adb shell am start -n vn.edu.qnu.st.nambede/.MainActivity`.

Khóa debug nằm trong repo (`app/debug.keystore`, mật khẩu `android`, chỉ để phát triển). Bản build trên máy nào, trong Docker hay trên CI cũng ký cùng một khóa, nên bản mới luôn cài đè được bản cũ mà vẫn giữ phiên đăng nhập.

## Build và test không cần cài Android Studio

Mọi thứ chạy trong Docker (máy Apple Silicon cũng chạy được nhờ `--platform linux/amd64`):

```bash
cd android
docker run --rm --platform linux/amd64 -v "$PWD":/workspace -v nambede-gradle:/root/.gradle \
  -w /workspace ghcr.io/cirruslabs/android-sdk:35 \
  ./gradlew --no-daemon -Dorg.gradle.vfs.watch=false -Pkotlin.compiler.execution.strategy=in-process \
  assembleDebug testDebugUnitTest
```

- APK: `app/build/outputs/apk/debug/app-debug.apk`.
- **Bản release**: thay `assembleDebug` bằng `assembleRelease`, ra `app/build/outputs/apk/release/app-release.apk`. R8 bỏ mã và tài nguyên không dùng nên APK còn khoảng 1,7 MB (bản debug khoảng 11 MB). Luật giữ lại model JSON và API Retrofit nằm trong `app/proguard-rules.pro`. Mặc định ký bằng khóa debug để cài thử; muốn ký bằng khóa riêng thì thêm `-PnambedeKeystore=/đường/dẫn/key.jks -PnambedeKeystorePassword=... -PnambedeKeyAlias=... -PnambedeKeyPassword=...` (không lưu mật khẩu trong repo).
- Unit test: đọc JSON thật của gateway, gắn token, xử lý lỗi và 401, định dạng điểm và ngày giờ, số thông báo chưa đọc và đường dẫn của thông báo.
- **Test gọi gateway thật**: thêm `--network nambede_default -e NAMBEDE_API_URL=http://gateway:8000/api/` vào lệnh trên. Test đăng nhập bằng `student1@nambede.local` rồi gọi dashboard, lớp, bài tập, luyện tập, từ vựng, xếp hạng bằng chính client của ứng dụng.
- **Ảnh màn hình** (Paparazzi, không cần máy ảo): `recordPaparazziDebug` vẽ các màn với dữ liệu mẫu vào `app/src/test/snapshots/images`, `verifyPaparazziDebug` so sánh với ảnh đã lưu. Ngày giờ trong test theo giờ Việt Nam nên ảnh giống nhau trên mọi máy.
- CI của GitLab (`.gitlab-ci.yml` ở thư mục gốc) chạy `verifyPaparazziDebug assembleDebug assembleRelease` trong cùng image này và cho tải hai APK về.
