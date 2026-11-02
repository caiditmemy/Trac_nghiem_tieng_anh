Môn bà Mỹ

# Web (React + Vite)

Giao diện web của NamBeDe. Chỉ gọi **API Gateway** qua đường dẫn `/api` cùng domain, không gọi trực tiếp service nào.

- React 19, Vite 8, TypeScript, Tailwind CSS 4, shadcn/ui (style `base-nova`), React Router 8.
- Phase 1: đăng nhập, sinh viên tự đăng ký, trang chủ theo vai trò (`/admin`, `/teacher`, `/student`), trang quản lý người dùng cho admin (tạo tài khoản, khóa / mở khóa, chuyển FREE / VIP).
- Phase 2: admin dùng sidebar bên trái. Giảng viên tạo lớp, chép mã lớp, quản lý sinh viên. Sinh viên nhập mã để tham gia hoặc rời lớp. Admin xem và xóa mọi lớp.
- Phase 3: trang Ngân hàng câu hỏi cho giảng viên và admin: chủ đề, câu trắc nghiệm 4 đáp án, lọc theo chủ đề, tìm kiếm.
- Phase 4: giảng viên giao bài từ ngân hàng (chọn lớp, hạn nộp, câu hỏi theo thứ tự), theo dõi số bài đã nộp, xem điểm, tỉ lệ làm đúng từng câu và bài làm của từng sinh viên. Sinh viên làm bài (đáp án lưu ngay khi chọn), nộp một lần, xem điểm, đáp án đúng và giải thích. Dashboard có bài tập đang mở và bài cần làm.
- Phase 5: sinh viên luyện tập ngẫu nhiên hoặc theo chủ đề (FREE tối đa 20 câu mỗi lượt, VIP 50 câu), xem điểm, giải thích, điểm hoạt động ngay sau khi nộp; sổ từ vựng riêng có chế độ che nghĩa để tự kiểm tra; bảng xếp hạng tuần cho mọi vai trò. Dashboard sinh viên có chuỗi ngày học, tổng điểm, hạng tuần. Trên màn hình vừa, thanh trên cùng chỉ còn icon.
- Phase 6: trang Tài khoản của tôi cho mọi vai trò (đổi họ tên, đổi mật khẩu), nhập câu hỏi từ Excel hoặc CSV trong Ngân hàng câu hỏi (tải file mẫu, xem trước từng dòng, nhập các dòng hợp lệ), tab trình duyệt hiện tên trang, các trang sau đăng nhập chỉ tải khi mở.

## Chạy

**Trong Docker** (cùng toàn bộ hệ thống, từ thư mục gốc): `docker compose up -d --build`, rồi mở http://nambede.dev.localhost. Container nginx phục vụ bản build và chuyển `/api` tới gateway (xem `nginx.conf`).

**Khi phát triển giao diện** (hot reload): giữ các service chạy bằng Docker, rồi

```bash
cd web
npm install
npm run dev      # http://localhost:5173, Vite chuyển /api tới gateway ở localhost:8000
npm run build    # kiểm tra kiểu và build
npm run lint
```

## Các trang (route)

| Khu vực | Đường dẫn | Bố cục |
|---|---|---|
| Chung | `/login`, `/register`; `/` chuyển theo vai trò | không có |
| `ADMIN` | `/admin`, `/admin/users`, `/admin/profile` | `AppShell` (thanh bên) |
| `TEACHER` | `/teacher`, `/teacher/profile`, `/teacher/classes`, `/teacher/exercises` | `PortalShell` (thanh trên) |
| `STUDENT` | `/student`, `/student/profile`, `/student/classes`, `/student/exercises` | `PortalShell` (thanh trên) |

Mỗi khu vực nằm trong `RequireAuth roles={[...]}`: chưa đăng nhập thì về `/login`, sai vai trò thì về `roleHome(role)`. Sau đăng nhập, trang đã nhớ chỉ được dùng nếu thuộc khu vực của người dùng.

## Cấu trúc `src/`

| Đường dẫn | Vai trò |
|---|---|
| `lib/api.ts` | Gọi gateway, gắn JWT, chuyển lỗi thành câu tiếng Việt (`errorText`); `upload` gửi file, `download` tải file |
| `lib/document-title.ts` | Tên trang trên tab trình duyệt, `PageHeader` tự đặt |
| `lib/auth.ts`, `components/AuthProvider.tsx` | Phiên đăng nhập, `useAuth()`, `RequireAuth` (chặn route theo vai trò, sai vai trò thì về trang chủ của mình), `HomeRedirect` |
| `lib/roles.ts` | `roleHome(role)`: `/admin`, `/teacher`, `/student`; `isInRoleArea`, `postLoginPath` |
| `lib/labels.ts` | Nhãn tiếng Việt và màu badge cho vai trò, trạng thái, gói tài khoản |
| `lib/theme.ts`, `components/layout/ThemeProvider.tsx` | Chế độ sáng / tối / theo hệ thống |
| `components/layout/` | Admin: `AppShell` (thanh bên thu gọn được, header có breadcrumb). Giảng viên, sinh viên: `PortalShell` + `PortalNav` (thanh trên cùng). `navigation.ts` (menu từng vai trò), `UserMenu`, `ThemeToggle` |
| `components/common/` | `Logo`, `BrandMark`, `PageHeader`, `StatCard`, `StatusBadge`, `DataTable`, `EmptyState`, `ErrorState`, `LoadingState`, `ConfirmDialog`, `FormDialogShell`, `UserAvatar` |
| `pages/` | Chung: `LoginPage`, `RegisterPage`, `ProfilePage`, `ComingSoonPage`, `NotFoundPage`. `pages/admin/`: `AdminDashboardPage`, `UsersPage`. `pages/teacher/`: `TeacherDashboardPage`. `pages/student/`: `StudentDashboardPage`. Các trang sau đăng nhập được tải khi mở (`lazy` trong `App.tsx`). Trang lớp học, bài tập, luyện tập... được thêm vào thư mục của vai trò ở các sprint sau |
| `components/ui/` | Component shadcn (style `base-nova`), thêm bằng `npx shadcn add ...` |

## Giao diện

Thiết kế theo frontend của dự án `rental-room-management`:

- Huy hiệu Trường Đại học Quy Nhơn ở `public/logo.svg`, chỉ dùng qua `Logo` và `BrandMark`. Dùng nguyên trạng: không đổi màu, không bóp méo. Dưới 48px luôn đi kèm chữ, đứng một mình chỉ từ 96px (trang đăng nhập, 404).
- Màu nhận diện `#0066CA` chỉ dùng ở trang đăng nhập và đăng ký; phần còn lại giữ bảng màu shadcn.
- Thông báo dùng toast (`sonner`); xóa, rời lớp, nộp bài dùng `ConfirmDialog`; tạo, sửa dùng `FormDialogShell`.
- Bảng dùng `DataTable`: trên điện thoại mỗi dòng thành một thẻ.
