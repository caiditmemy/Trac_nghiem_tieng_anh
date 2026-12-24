# Gói nâng cấp nghiệp vụ NamBeDe (Adaptive Learning & Analytics)

Gói code này bổ sung 4 yêu cầu chính cho dự án NamBeDe:

1. **class-service**: Điều phối sĩ số mở lớp (`min_students`, `max_students`, `status`: `OPEN` / `FULL` / `BELOW_MIN` / `CLOSED`).
2. **exercise-service**: Lộ trình thích ứng (`pass_score`, `max_attempts`, `exercise_type`: `STANDARD` / `REMEDIAL` / `ADVANCED`), tự phân luồng `UNLOCK_ADVANCED`, `UNLOCK_NEXT_UNIT`, `GENERATE_REMEDIAL`, và DTO thống kê phổ điểm + câu hỏi hay sai nhất cho giảng viên.
3. **learning-service**: Phân loại câu hỏi theo độ khó (`BASIC` / `INTERMEDIATE` / `ADVANCED`) và luồng Admin duyệt câu hỏi (`PENDING` / `APPROVED` / `REJECTED`).
4. **notification-service**: Gửi email thông báo kết quả bài tập qua Gmail SMTP (`app/mailer.py`).
5. **web**: Component `ClassAnalytics.tsx` hiển thị phổ điểm và bảng tỉ lệ câu đúng/sai cho giảng viên.

## Cách tích hợp
- Copy từng file theo đúng đường dẫn tương ứng vào repo `NamBeDe`.
- Chạy migration SQL mới (`V2__*.sql` và `002_*.sql`).
- Thêm các biến từ `.env.smtp.example` vào `.env` của bạn (dùng Gmail App Password 16 ký tự).
