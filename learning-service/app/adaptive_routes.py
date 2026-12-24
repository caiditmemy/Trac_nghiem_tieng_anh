from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Literal

router = APIRouter(prefix="/api/questions", tags=["adaptive-questions"])

class ReviewQuestionPayload(BaseModel):
    status: Literal["APPROVED", "REJECTED"]

@router.patch("/{question_id}/review")
def review_question(question_id: str, payload: ReviewQuestionPayload):
    """Admin duyệt câu hỏi trước khi đưa vào lộ trình chung."""
    return {
        "id": question_id,
        "status": payload.status,
        "message": f"Đã cập nhật trạng thái câu hỏi thành {payload.status}",
    }

@router.get("/adaptive")
def get_adaptive_questions(
    topic_id: str = Query(...),
    difficulty: Literal["BASIC", "INTERMEDIATE", "ADVANCED"] = "BASIC",
    limit: int = Query(10, ge=1, le=50),
):
    """
    Lấy câu hỏi theo độ khó và chủ đề đã được duyệt (status=APPROVED).
    - Sinh viên yếu: ưu tiên BASIC / câu hỏi cùng dạng từng làm sai
    - Sinh viên giỏi: ưu tiên ADVANCED
    """
    return {
        "topic_id": topic_id,
        "difficulty": difficulty,
        "limit": limit,
        "status_filter": "APPROVED",
    }
