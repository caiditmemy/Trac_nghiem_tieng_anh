# Bài 10. Web React

## Mục tiêu

- Nắm cấu trúc ứng dụng React của dự án và công cụ đi kèm.
- Hiểu cách web giữ phiên đăng nhập, chặn trang theo vai trò, xử lý khi token hết hạn.
- Đọc được lớp gọi API chung và cách đổi lỗi thành câu tiếng Việt.
- Chạy giao diện ở chế độ phát triển (hot reload) và thêm được một trang mới.

## Đọc code

Thư mục: `web/src/`.

1. `App.tsx`: mọi route và trang tương ứng.
2. `components/AuthProvider.tsx`, `lib/auth.ts`: phiên đăng nhập, `RequireAuth`.
3. `lib/api.ts`: gọi API, lỗi, token.
4. `pages/DashboardPage.tsx`: một trang đổi nội dung theo vai trò.
5. `pages/TakeExercisePage.tsx`: trang làm bài, lưu đáp án liên tục.
6. `components/layout/`: khung trang cho admin (`AppShell`) và cho giảng viên, sinh viên (`PortalShell`).

## 1. Công cụ

| Công cụ | Dùng để |
|---|---|
| React 19, TypeScript | Giao diện theo component, có kiểu dữ liệu |
| Vite | Chạy thử có hot reload, build ra file tĩnh |
| React Router | Định tuyến phía trình duyệt |
| Tailwind CSS 4, shadcn/ui (kiểu `base-nova`) | Giao diện; component nằm ngay trong `components/ui`, sửa được |
| React Compiler | Tự tối ưu việc vẽ lại component |
| oxlint | Kiểm tra code (lint) |

## 2. Cấu trúc

| Thư mục | Chứa |
|---|---|
| `pages/` | Mỗi file một trang: Login, Register, Dashboard, Users, Classes, ClassDetail, QuestionBank, Exercises, AssignExercise, ExerciseDetail, Practice, PracticeSession, Vocabulary, Ranking, Profile, NotFound |
| `lib/` | Không có giao diện: `api.ts` (gọi API), `classes.ts`, `exercises.ts`, `practice.ts`, `questions.ts` (các API theo nghiệp vụ), `labels.ts`, `format.ts` (nhãn tiếng Việt, định dạng số và ngày) |
| `components/` | Phần dùng lại: hộp thoại tạo lớp, câu hỏi, nhập Excel, phần đáp án, phần chấm điểm |
| `components/layout/` | Khung trang, thanh bên của admin, thanh trên của giảng viên và sinh viên, đổi giao diện sáng / tối |
| `components/ui/` | Component của shadcn/ui: nút, bảng, hộp thoại, ô nhập… |
| `types.ts` | Kiểu TypeScript khớp với JSON của gateway |

## 3. Route theo vai trò

```tsx
<Route element={<RequireAuth roles={["STUDENT"]} />}>
  <Route path="/practice" element={<PracticePage />} />
  <Route path="/practice/:id" element={<PracticeSessionPage />} />
  <Route path="/vocabulary" element={<VocabularyPage />} />
</Route>
<Route element={<RequireAuth roles={["TEACHER"]} />}>
  <Route path="/exercises/new" element={<AssignExercisePage />} />
</Route>
<Route element={<RequireAuth roles={["TEACHER", "ADMIN"]} />}>
  <Route path="/classes/:id" element={<ClassDetailPage />} />
  <Route path="/questions" element={<QuestionBankPage />} />
</Route>
<Route element={<RequireAuth roles={["ADMIN"]} />}>
  <Route path="/users" element={<UsersPage />} />
</Route>
```

```tsx
export function RequireAuth({ roles }: { roles?: Role[] }) {
  const { user, loading, signedOut } = useAuth()
  const location = useLocation()
  if (loading) return <SessionLoading />
  if (!user) {
    return <Navigate to="/login" replace state={signedOut ? undefined : { from: location.pathname }} />
  }
  if (roles && !roles.includes(user.role)) {
    return <Navigate to="/dashboard" replace />
  }
  return <Outlet />
}
```

- Chưa đăng nhập: chuyển về `/login`, nhớ trang đang mở để đăng nhập xong quay lại.
- Sai vai trò: chuyển về `/dashboard`.
- Đây chỉ là **trải nghiệm người dùng**, không phải bảo mật. Ai cũng sửa được JavaScript trên máy mình; bảo mật thật nằm ở service (bài 3). Sinh viên gõ thẳng `/users` thì bị chuyển trang, còn gọi thẳng `GET /api/users` thì Auth Service trả 403.

## 4. Phiên đăng nhập

- Token lưu ở `localStorage["nambede.token"]`; thông tin người dùng chỉ giữ trong bộ nhớ.
- Mở lại trang: có token thì gọi `GET /users/me` để lấy lại người dùng; thất bại thì coi như chưa đăng nhập.
- Đăng xuất: xóa token ở trình duyệt, không cần gọi API (JWT không có phiên phía máy chủ).

**Khi token hết hạn** giữa chừng:

1. Một request có kèm token nhận 401. `api.ts` xóa token và báo cho `AuthProvider`.
2. `AuthProvider` đặt người dùng về `null`.
3. `RequireAuth` thấy chưa đăng nhập, chuyển về `/login` và nhớ trang đang mở.
4. Đăng nhập lại, web quay về đúng trang đó.

Đăng nhập sai mật khẩu cũng là 401 nhưng không kích hoạt luồng này, vì request đăng nhập không kèm token.

## 5. Gọi API

```ts
export async function api<T>(path: string, { method = "GET", body, auth = true }: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" }
  if (body !== undefined) headers["Content-Type"] = "application/json"
  const token = auth ? tokenStore.get() : null
  if (token) headers.Authorization = `Bearer ${token}`
  ...
}
```

- Địa chỉ gốc là `import.meta.env.VITE_API_URL ?? "/api"`: mặc định gọi `/api` trên **cùng địa chỉ** với trang web.
- Lỗi được đổi thành `ApiError(status, message)`, `message` đọc từ trường `message` (service Java, gateway) hoặc `detail` (FastAPI).
- Không kết nối được máy chủ: `ApiError(0, "Network error")`.
- `errorText(err, overrides)` đổi mã lỗi thành câu tiếng Việt; mỗi trang có thể ghi đè cho tình huống riêng, ví dụ hộp tham gia lớp gọi `errorText(err, { 404: "Không tìm thấy lớp với mã này.", 409: "Bạn đã ở trong lớp này rồi." })`.
- Mỗi nghiệp vụ có file API riêng trong `lib/`, ví dụ `classApi.join(code)` gọi `POST /classes/join`. Trang không viết đường dẫn API trực tiếp.

## 6. Tải trang theo nhu cầu

12 trang được tải bằng `lazy(() => import(...))`: trình duyệt chỉ tải code của trang khi mở trang đó, nên lần đầu vào web nhanh hơn. Khung trang bọc nội dung trong `<Suspense fallback={<LoadingState />}>`, nên thanh menu vẫn đứng yên trong lúc trang mới đang tải. Bốn trang hay mở nhất (Đăng nhập, Đăng ký, Tổng quan, Không tìm thấy) được tải sẵn.

Mỗi trang đặt tiêu đề tab trình duyệt qua `useDocumentTitle`, ví dụ "Bài tập · NamBeDe".

## 7. Ba luồng trang đáng đọc

**Làm bài** (`TakeExercisePage.tsx`): mỗi lần sinh viên chọn đáp án, trang gọi `POST /submissions/{id}/answer` ngay. Các lời gọi được **xếp hàng nối tiếp**: chọn nhanh A rồi C thì C luôn được lưu sau A, đáp án cuối cùng thắng. Nút Nộp bài chờ các lần lưu còn dở xong rồi mới gọi `submit`.

**Luyện tập** (`PracticeSessionPage.tsx`): đáp án chỉ giữ ở trình duyệt (bản nháp trong `sessionStorage`), nộp một lần cả lượt. Tải lại trang không mất bài đang làm.

**Chuông thông báo** (`components/layout/NotificationBell.tsx`, chỉ sinh viên): gọi `GET /api/notifications` khi mở trang, mỗi phút một lần và mỗi khi mở menu; số chưa đọc hiện trên chuông. Bấm một thông báo thì đánh dấu đã đọc rồi mở `link` của nó. Notification Service tắt thì chuông vẫn hiện, chỉ không có số: một phần phụ của giao diện không được làm hỏng cả trang.

**Nhập câu hỏi từ Excel** (`QuestionImportDialog.tsx`): gọi `dryRun=true` để xem trước từng dòng và lỗi của dòng đó, người dùng xác nhận mới gọi `dryRun=false`. Đây là mẫu "xem trước rồi mới làm" cho thao tác ghi nhiều dữ liệu một lúc.

## 8. Chạy thử và triển khai

**Phát triển có hot reload** (cần Node 24):

```bash
cd web
npm install
npm run dev        # http://localhost:5173, sửa code là trang tự cập nhật
```

Vite chuyển `/api` tới `http://localhost:8000` (`vite.config.ts`), nên vẫn dùng hệ thống đang chạy trong Docker.

**Triển khai**: `Dockerfile` hai bước: `node:24-alpine` chạy `npm ci` và `npm run build` (kiểm tra kiểu bằng `tsc -b` rồi `vite build`), sau đó `nginx:stable-alpine` phục vụ thư mục `dist`. Nginx chuyển `/api/` tới gateway và trả `index.html` cho mọi đường dẫn khác, để React Router xử lý (ví dụ tải lại trang ở `/classes/3`).

**Kiểm tra chất lượng**: `npm run lint` (oxlint), `npm test` (Vitest, chạy trong trình duyệt giả lập jsdom) và `npm run build` (kiểm tra kiểu TypeScript). Test nằm cạnh code: `lib/api.test.ts` kiểm tra thông báo lỗi tiếng Việt, việc gắn token và đăng xuất khi gặp 401; `components/AuthProvider.test.tsx` kiểm tra `RequireAuth` (chưa đăng nhập thì về `/login`, sai vai trò thì về `/dashboard`) bằng Testing Library. CI chạy cả ba bước.

## Thực hành

1. Chạy `npm run dev`, mở http://localhost:5173. Đổi một dòng chữ trên trang Tổng quan của sinh viên, xem trang tự cập nhật.
2. Đăng nhập sinh viên, mở DevTools (F12) tab Network: xem các request khi mở trang Tổng quan. Có mấy request tới `/api`? So với trang Tổng quan của giảng viên.
3. Đăng nhập, rồi trong tab Application của DevTools sửa giá trị `nambede.token` thành chuỗi bất kỳ. Bấm sang trang khác: điều gì xảy ra? Lần theo 4 bước ở mục 4.
4. Thêm một trang "Giới thiệu" ở `/about` cho mọi người đã đăng nhập: tạo `pages/AboutPage.tsx`, thêm route, thêm mục menu trong `components/layout/navigation.ts`.

## Câu hỏi ôn tập

1. Vì sao chặn route theo vai trò ở web không phải là bảo mật?
2. Vì sao web giữ token trong `localStorage` nhưng giữ thông tin người dùng chỉ trong bộ nhớ, và gọi lại `/users/me` mỗi lần mở trang?
3. Vì sao trang làm bài phải xếp hàng các lời lưu đáp án?
4. Vì sao web chạy qua nginx không cần CORS, còn `npm run dev` thì cần?
