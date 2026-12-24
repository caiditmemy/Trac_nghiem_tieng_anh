import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")

def send_learning_result_email(to_email: str, score: float, status: str, weak_topics: list, unlocked_next: bool):
    subject = f"[NamBeDe] Kết quả học tập: {'ĐẠT' if status == 'PASSED' else 'CẦN BỔ SUNG'}"
    extra_html = ""
    if status == "NEEDS_REMEDIAL" and weak_topics:
        topics = ", ".join(weak_topics)
        extra_html = f"<p><b>Dạng bài cần củng cố:</b> {topics}. Hệ thống đã tạo <b>bài tập bổ sung</b> cho bạn trước khi làm lại.</p>"
    elif unlocked_next:
        extra_html = "<p>Chúc mừng! Bạn đã <b>mở khóa bài học tiếp theo</b> trong lộ trình.</p>"

    body_html = f"""
    <div style="font-family: Arial, sans-serif; line-height: 1.6;">
        <h3>Kết quả bài làm của bạn</h3>
        <p><b>Điểm số:</b> {score}/10</p>
        <p><b>Trạng thái:</b> {status}</p>
        {extra_html}
        <p>Truy cập hệ thống NamBeDe để xem chi tiết đáp án và lộ trình học.</p>
    </div>
    """

    msg = MIMEMultipart()
    msg["From"] = SMTP_USER
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body_html, "html", "utf-8"))

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASSWORD)
        server.send_message(msg)
