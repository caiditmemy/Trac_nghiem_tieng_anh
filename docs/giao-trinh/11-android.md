# Bài 11. Ứng dụng Android

## Mục tiêu

- Nắm cấu trúc app Android của dự án (Kotlin, Jetpack Compose) và cách nó dùng chung gateway với web.
- Hiểu tầng gọi API: Retrofit, gắn token, đổi lỗi, đăng xuất khi 401.
- Đọc được mẫu ViewModel, Route, Content và lý do tách như vậy.
- Chạy app trên máy ảo, chạy test và test ảnh màn hình.

## Đọc code

Thư mục: `android/app/src/main/java/vn/edu/qnu/st/nambede/`.

1. `AppContainer.kt`: một `SessionStore` và một `ApiClient` cho cả app.
2. `data/NamBeDeApi.kt`, `data/ApiClient.kt`, `data/Models.kt`, `data/SessionStore.kt`: gọi API và phiên đăng nhập.
3. `ui/common/Remote.kt`: lớp ViewModel nền.
4. `ui/exercises/Exercises.kt`: một màn hình theo mẫu Route và Content.
5. `ui/MainScaffold.kt`: thanh dưới 5 tab, điều hướng.
6. `ui/exercises/TakeExercise.kt`: màn làm bài.

## 1. Công cụ

Kotlin 2.0, Jetpack Compose (giao diện viết bằng code, không có file XML), Navigation Compose, Retrofit và OkHttp (gọi HTTP), kotlinx.serialization (JSON), Paparazzi (test ảnh màn hình). `minSdk 26` (Android 8.0), `targetSdk 35`.

App dành cho **sinh viên**: đăng nhập bằng tài khoản giảng viên hay admin sẽ được nhắc dùng web.

## 2. Cấu trúc

| Đường dẫn | Vai trò |
|---|---|
| `data/NamBeDeApi.kt` | Interface Retrofit, 22 API của gateway mà app dùng |
| `data/ApiClient.kt` | Gắn `Authorization: Bearer`, đổi lỗi HTTP thành `ApiException`, 401 thì xóa phiên |
| `data/Models.kt` | Data class `@Serializable` khớp với JSON của gateway |
| `data/SessionStore.kt` | Lưu token và người dùng trong SharedPreferences, phát ra `StateFlow<User?>` |
| `data/Errors.kt` | Câu lỗi tiếng Việt theo mã trạng thái |
| `ui/NamBeDeApp.kt` | Chưa đăng nhập: màn đăng nhập; đã đăng nhập: `MainScaffold` |
| `ui/MainScaffold.kt` | Thanh trên, 5 tab ở dưới, các route |
| `ui/<màn hình>/` | `login`, `home`, `exercises`, `practice`, `vocabulary`, `ranking`, `profile` |
| `ui/common/` | Thành phần dùng chung: thẻ số liệu, trạng thái tải và lỗi, định dạng điểm, ngày giờ |

## 3. Gọi API

```kotlin
@GET("exercises")
suspend fun exercises(): List<ExerciseSummary>

@POST("exercises/{id}/start")
suspend fun startExercise(@Path("id") exerciseId: Long): Submission
```

Mỗi API là một hàm `suspend` trong interface; Retrofit tự sinh phần gọi HTTP. Đường dẫn tương đối với địa chỉ gốc `API_BASE_URL`.

```kotlin
.addInterceptor { chain ->
    val token = session.token
    val request = chain.request()
    chain.proceed(if (token == null) request else request.newBuilder().header("Authorization", "Bearer $token").build())
}
...
suspend fun <T> call(block: suspend NamBeDeApi.() -> T): T {
    try { return api.block() }
    catch (error: HttpException) {
        val body = error.response()?.errorBody()?.string()
        val parsed = body?.let { runCatching { json.decodeFromString(ErrorBody.serializer(), it) }.getOrNull() }
        if (error.code() == 401 && session.token != null) session.clear()
        throw ApiException(error.code(), parsed?.message ?: parsed?.detail ?: error.message())
    } catch (error: IOException) { throw ApiException(0, "Network error") }
}
```

- **Interceptor** gắn token vào mọi request, như `api.ts` của web.
- `call { ... }` đổi mọi lỗi về một kiểu `ApiException(status, message)`; màn hình chỉ cần bắt một loại lỗi.
- 401 khi đang có token: xóa phiên, app tự quay về màn đăng nhập (mục 4).
- Không kết nối được: mã 0, `Errors.kt` hiện "Không kết nối được máy chủ. Kiểm tra mạng và địa chỉ gateway."
- JSON đọc với `ignoreUnknownKeys = true`: gateway thêm trường mới không làm app cũ hỏng.

So với web, app không có đăng ký, rời lớp, hay các API của giảng viên và admin: app chỉ làm những gì sinh viên cần trên điện thoại.

## 4. Phiên đăng nhập

- `SessionStore` lưu token và người dùng (dạng JSON) trong SharedPreferences `nambede.session`, phát ra `StateFlow<User?>`.
- `NamBeDeApp` theo dõi luồng đó: `null` thì hiện màn đăng nhập, có người dùng thì hiện `MainScaffold`. Nhờ vậy `session.clear()` ở bất kỳ đâu (đăng xuất, nhận 401) đều đưa người dùng về màn đăng nhập mà không cần điều hướng bằng tay.
- Mở app: có token thì gọi `/users/me` để cập nhật; mất mạng thì vẫn dùng người dùng đã lưu.
- Đổi mật khẩu sai mật khẩu hiện tại trả **403** chứ không phải 401, nên không bị đăng xuất nhầm (Auth Service cố ý chọn mã này).

## 5. ViewModel, Route và Content

```kotlin
data class Remote<T>(val data: T? = null, val loading: Boolean = true, val error: String? = null)

abstract class LoadingViewModel<T> : ViewModel() {
    private val _state = MutableStateFlow(Remote<T>())
    val state: StateFlow<Remote<T>> = _state.asStateFlow()
    protected abstract suspend fun fetch(): T
    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(loading = true, error = null) }
            try { _state.value = Remote(data = fetch(), loading = false) }
            catch (error: CancellationException) { throw error }
            catch (error: Exception) { _state.update { it.copy(loading = false, error = errorText(error, errorOverrides)) } }
        }
    }
}
```

Mỗi màn hình có ba phần, ví dụ trong `Exercises.kt`:

| Phần | Việc |
|---|---|
| `ExercisesViewModel` | Kế thừa `LoadingViewModel`, `fetch()` gọi `client.call { exercises() }` |
| `ExercisesRoute` | Tạo ViewModel, gọi `load()`, theo dõi `state`, nối các thao tác |
| `ExercisesContent(state, ...)` | **Chỉ vẽ** từ dữ liệu được truyền vào, không biết gì về mạng |

Tách Content ra cho phép vẽ màn hình với dữ liệu mẫu mà không cần máy chủ: Paparazzi gọi thẳng `ExercisesContent` để chụp ảnh (mục 8). ViewModel còn giữ dữ liệu khi xoay màn hình, vì nó sống lâu hơn giao diện.

Dự án không dùng thư viện tiêm phụ thuộc (Hilt, Koin): `AppContainer` được truyền tay xuống các màn hình. Với app cỡ này, cách đó đủ rõ ràng.

## 6. Điều hướng

`MainScaffold` có 5 tab (`home`, `exercises`, `practice`, `vocabulary`, `ranking`) và các route con (`exercise/{id}`, `practice/{id}`, `profile`). Thanh dưới chỉ hiện ở các tab; ở route con có nút quay lại. Chuyển tab giữ lại trạng thái của tab cũ (`saveState`, `restoreState`), nên quay lại tab Bài tập vẫn ở đúng chỗ đang xem.

**Làm bài** (`TakeExercise.kt`) giống web: mỗi lần chọn đáp án là lưu ngay; các lần lưu đi qua một `Mutex` nên luôn theo đúng thứ tự; Nộp bài chờ các lần lưu xong. **Luyện tập** giữ đáp án trong ViewModel và gửi một lần khi nộp.

## 7. Địa chỉ gateway

```kotlin
val apiBaseUrl = (findProperty("nambedeApiUrl") as String?) ?: "http://10.0.2.2:8000/api/"
buildConfigField("String", "API_BASE_URL", "\"$apiBaseUrl\"")
```

- Trong máy ảo Android, `10.0.2.2` là địa chỉ của máy tính đang chạy máy ảo, nên `10.0.2.2:8000` là gateway trong Docker.
- Điện thoại thật cùng Wi-Fi: build với IP của máy tính, ví dụ `-PnambedeApiUrl=http://192.168.1.10:8000/api/`.
- App cho phép HTTP không mã hóa (`usesCleartextTraffic`) vì gateway lúc học chạy HTTP. Bản phát hành thật phải dùng HTTPS.

## 8. Test

| File | Số test | Nội dung |
|---|---|---|
| `data/ApiClientTest` | 6 | Dựng máy chủ giả **MockWebServer**: header Bearer, đường dẫn; lỗi kèm thông báo; 401 xóa phiên; DELETE trả 204; 403 khi đổi mật khẩu không xóa phiên; mất mạng |
| `data/ModelsTest` | 7 | Đọc JSON thật của gateway: dashboard (kể cả các ô `null` khi service tắt), bài làm, lượt luyện tập, xếp hạng, từ vựng |
| `ui/FormatTest` | 4 | Điểm có dấu phẩy thập phân, giờ Việt Nam, thời gian còn lại |
| `ui/ProfileTest` | 2 | Kiểm tra mật khẩu mới, chữ viết tắt của tên |
| `ui/ScreenshotTest` | 11 | **Paparazzi** vẽ 11 màn với dữ liệu mẫu và so từng điểm ảnh với ảnh đã lưu trong `app/src/test/snapshots/images` |
| `data/LiveGatewayTest` | 1 | Gọi gateway thật bằng chính `ApiClient`; chỉ chạy khi có biến `NAMBEDE_API_URL` |

Test chạy trên máy tính (JVM), không cần máy ảo. Múi giờ của test cố định là `Asia/Ho_Chi_Minh` và đồng hồ cố định, nên ảnh chụp giống nhau trên mọi máy.

Kiểm tra trên máy ảo thật: `make smoke` (bài 12).

## 9. Build và chạy

| Việc | Lệnh |
|---|---|
| Build, mở máy ảo, cài, mở app | `make android` (Windows: `py scripts\deploy.py android`) |
| Tự kiểm tra trên máy ảo | `make smoke` |
| Bản release | `assembleRelease`: R8 bỏ mã và tài nguyên không dùng, APK khoảng 1,7 MB thay vì 11 MB |
| Build trong Docker, test, ảnh màn hình | xem [`android/readme.md`](../../android/readme.md) |

Khóa ký bản debug nằm trong repo (`app/debug.keystore`, chỉ để phát triển), nên APK build trên máy nào, trong Docker hay trên CI cũng cài đè lên nhau được. Khóa của bản phát hành thật không bao giờ được đưa vào repo: truyền qua thuộc tính Gradle `nambedeKeystore`, `nambedeKeystorePassword`…

## Thực hành

1. `make android`, rồi `make smoke`. Mở các ảnh trong `android/app/build/smoke/`.
2. Trên máy ảo, đăng nhập `student1`. Trên web, admin chuyển `student1` sang VIP. Mở lại tab Luyện tập trên app: giới hạn số câu đổi chưa? Vì sao không cần đăng nhập lại? (bài 6)
3. Tắt Learning Service, kéo để tải lại màn Tổng quan trên app: ô nào hiện "—"? Bật lại.
4. Thêm hiển thị email dưới lời chào trên màn Tổng quan (`ui/home/Home.kt`). Chạy `verifyPaparazziDebug`: ảnh nào báo khác? Chạy `recordPaparazziDebug` để lưu ảnh mới nếu thay đổi là cố ý.
5. Đọc `AndroidManifest.xml` và hai file `res/xml/backup_rules.xml`, `res/xml/data_extraction_rules.xml`: token nằm trong SharedPreferences `nambede.session`. Nếu file đó được sao lưu thì rủi ro là gì? Vì sao chỉ đặt `allowBackup="false"` là chưa đủ trên Android 12 trở lên?

## Câu hỏi ôn tập

1. Vì sao `session.clear()` ở bất kỳ đâu cũng đưa người dùng về màn đăng nhập?
2. Tách Content khỏi Route được lợi gì cho test?
3. Vì sao app dùng `10.0.2.2` mà không dùng `localhost`?
4. Vì sao đổi mật khẩu sai trả 403 chứ không phải 401?
