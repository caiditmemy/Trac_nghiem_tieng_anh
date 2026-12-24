import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")

def send_email(to_email: str, subject: str, html_body: str) -> bool:
    """Gửi email qua Gmail SMTP (yêu cầu App Password 16 ký tự)."""
    if not SMTP_USER or not SMTP_PASSWORD or not to_email:
        print(f"[MAIL MOCK] To: {to_email} | Subject: {subject}")
        return False

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"NamBeDe E-Learning <{SMTP_USER}>"
    msg["To"] = to_email
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASSWORD)
        server.sendmail(SMTP_USER, to_email, msg.as_string())
    return True

def send_exercise_result_email(student_email: str, exercise_title: str, score: float, passed: bool, next_action: str) -> bool:
    status_text = "ĐẠT" if passed else "CHƯA ĐẠT"
    action_text = {
        "UNLOCK_ADVANCED": "Bạn đạt kết quả xuất sắc! Hệ thống đã mở khóa bài tập Nâng cao.",
        "UNLOCK_NEXT_UNIT": "Bạn đã vượt qua chặng này và được mở khóa bài tiếp theo.",
        "GENERATE_REMEDIAL": "Hệ thống đã tạo bài tập bổ sung dựa trên các câu bạn làm sai.",
    }.get(next_action, "")

    html = f"""
    <div style="font-family: Arial, sans-serif; line-height: 1.6;">
        <h3>Kết quả bài tập: {exercise_title}</h3>
        <p>Điểm số: <b>{score:.2f}/10</b> — Trạng thái: <b>{status_text}</b></p>
        <p>{action_text}</p>
        <hr />
        <small>Email tự động từ hệ thống NamBeDe E-Learning.</small>
    </div>
    """
    return send_email(student_email, f"[NamBeDe] Kết quả '{exercise_title}': {score:.2f}/10 ({status_text})", html)
