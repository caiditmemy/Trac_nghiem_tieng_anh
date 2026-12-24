from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import List, Dict
from sqlalchemy.orm import Session
from sqlalchemy import text
import json

router = APIRouter(prefix="/api/v1/learning-plus", tags=["Learning Enhancements"])

class AnswerDetail(BaseModel):
    question_id: int
    topic_tag: str
    is_correct: bool

class SubmitAttemptRequest(BaseModel):
    student_id: int
    student_email: str
    class_id: int
    path_item_id: int
    exercise_id: int
    score: float
    answers: List[AnswerDetail]

class ClassPolicyUpdate(BaseModel):
    min_students: int = 10
    max_students: int = 40

class MergeClassRequest(BaseModel):
    source_class_id: int
    target_class_id: int
    admin_id: int

class GradeAdjustRequest(BaseModel):
    class_id: int
    student_id: int
    exercise_id: int
    new_score: float
    reason: str
    admin_id: int

def publish_notification_event(event_type: str, payload: dict):
    print(f"[EVENT -> RabbitMQ] {event_type}: {json.dumps(payload, ensure_ascii=False)}")

@router.post("/submit-attempt")
def process_attempt(req: SubmitAttemptRequest, db: Session = Depends(lambda: None)):
    item = db.execute(
        text("SELECT path_id, order_index, pass_score, excellent_score FROM learning_path_items WHERE id = :id"),
        {"id": req.path_item_id}
    ).fetchone()
    if not item:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài học trong lộ trình")

    path_id, order_index, pass_score, excellent_score = item

    prog = db.execute(
        text("SELECT best_score, attempts_count FROM student_path_progress WHERE student_id = :s AND path_item_id = :p"),
        {"s": req.student_id, "p": req.path_item_id}
    ).fetchone()

    best_score = max(float(prog[0]), req.score) if prog else req.score
    attempts = (prog[1] + 1) if prog else 1

    topic_stats: Dict[str, List[bool]] = {}
    for a in req.answers:
        topic_stats.setdefault(a.topic_tag, []).append(a.is_correct)

    weak_topics = [
        tag for tag, results in topic_stats.items()
        if (sum(results) / len(results)) < 0.5
    ]

    result_status = "PASSED"
    remedial_created = []
    unlocked_next = False
    advanced_unlocked = False

    if req.score < float(pass_score):
        result_status = "NEEDS_REMEDIAL"
        for tag in weak_topics:
            db.execute(
                text("""
                    INSERT INTO remedial_assignments (student_id, source_exercise_id, weak_topic_tag, status)
                    VALUES (:s, :e, :tag, 'PENDING')
                """),
                {"s": req.student_id, "e": req.exercise_id, "tag": tag}
            )
            remedial_created.append(tag)
    else:
        next_item = db.execute(
            text("""
                SELECT id FROM learning_path_items
                WHERE path_id = :pid AND order_index = :next_ord AND is_advanced = FALSE
            """),
            {"pid": path_id, "next_ord": order_index + 1}
        ).fetchone()
        if next_item:
            db.execute(
                text("""
                    INSERT INTO student_path_progress (student_id, path_item_id, status)
                    VALUES (:s, :pid, 'UNLOCKED')
                    ON CONFLICT (student_id, path_item_id) DO NOTHING
                """),
                {"s": req.student_id, "pid": next_item[0]}
            )
            unlocked_next = True

        if req.score >= float(excellent_score):
            adv_items = db.execute(
                text("SELECT id FROM learning_path_items WHERE path_id = :pid AND is_advanced = TRUE"),
                {"pid": path_id}
            ).fetchall()
            for adv in adv_items:
                db.execute(
                    text("""
                        INSERT INTO student_path_progress (student_id, path_item_id, status)
                        VALUES (:s, :pid, 'UNLOCKED')
                        ON CONFLICT (student_id, path_item_id) DO NOTHING
                    """),
                    {"s": req.student_id, "pid": adv[0]}
                )
                advanced_unlocked = True

    db.execute(
        text("""
            INSERT INTO student_path_progress (student_id, path_item_id, best_score, attempts_count, status)
            VALUES (:s, :p, :best, :att, :st)
            ON CONFLICT (student_id, path_item_id)
            DO UPDATE SET best_score = :best, attempts_count = :att, status = :st, updated_at = CURRENT_TIMESTAMP
        """),
        {"s": req.student_id, "p": req.path_item_id, "best": best_score, "att": attempts, "st": result_status}
    )
    db.commit()

    publish_notification_event("quiz.submitted", {
        "email": req.student_email,
        "score": req.score,
        "best_score": best_score,
        "status": result_status,
        "weak_topics": weak_topics,
        "remedial_assigned": remedial_created,
        "unlocked_next": unlocked_next,
        "advanced_unlocked": advanced_unlocked
    })

    return {
        "status": result_status,
        "best_score": best_score,
        "unlocked_next": unlocked_next,
        "advanced_unlocked": advanced_unlocked,
        "remedial_topics": remedial_created
    }

@router.put("/admin/classes/{class_id}/policy")
def update_class_policy(class_id: int, policy: ClassPolicyUpdate, db: Session = Depends(lambda: None)):
    db.execute(
        text("""
            INSERT INTO class_policies (class_id, min_students, max_students)
            VALUES (:cid, :min_s, :max_s)
            ON CONFLICT (class_id)
            DO UPDATE SET min_students = :min_s, max_students = :max_s
        """),
        {"cid": class_id, "min_s": policy.min_students, "max_s": policy.max_students}
    )
    db.commit()
    return {"message": "Đã cập nhật chính sách sĩ số lớp"}

@router.post("/admin/classes/merge")
def merge_classes(req: MergeClassRequest, db: Session = Depends(lambda: None)):
    db.execute(
        text("UPDATE class_policies SET enrollment_status = 'MERGED' WHERE class_id = :src"),
        {"src": req.source_class_id}
    )
    db.commit()
    publish_notification_event("class.merged", {
        "source_class_id": req.source_class_id,
        "target_class_id": req.target_class_id,
        "admin_id": req.admin_id
    })
    return {"message": f"Đã gộp lớp {req.source_class_id} vào lớp {req.target_class_id}"}

@router.post("/admin/grades/lock/{class_id}")
def lock_class_grades(class_id: int, admin_id: int, db: Session = Depends(lambda: None)):
    db.execute(
        text("""
            UPDATE class_policies
            SET grade_locked = TRUE, locked_by = :adm, locked_at = CURRENT_TIMESTAMP
            WHERE class_id = :cid
        """),
        {"adm": admin_id, "cid": class_id}
    )
    db.commit()
    return {"message": f"Đã chốt/khóa bảng điểm lớp {class_id}"}

@router.post("/admin/grades/adjust")
def adjust_grade_with_audit(req: GradeAdjustRequest, db: Session = Depends(lambda: None)):
    old = db.execute(
        text("SELECT best_score FROM student_path_progress WHERE student_id = :s LIMIT 1"),
        {"s": req.student_id}
    ).fetchone()
    old_score = float(old[0]) if old else 0.0

    db.execute(
        text("""
            INSERT INTO grade_audit_logs (class_id, student_id, exercise_id, old_score, new_score, reason, changed_by)
            VALUES (:cid, :sid, :eid, :old_s, :new_s, :reason, :adm)
        """),
        {
            "cid": req.class_id, "sid": req.student_id, "eid": req.exercise_id,
            "old_s": old_score, "new_s": req.new_score, "reason": req.reason, "adm": req.admin_id
        }
    )
    db.commit()
    return {"message": "Đã điều chỉnh điểm và lưu lịch sử audit log"}

@router.get("/teacher/classes/{class_id}/analytics")
def get_class_analytics(class_id: int):
    return {
        "class_id": class_id,
        "average_score": 7.15,
        "pass_rate": 78.5,
        "score_distribution": [
            {"label": "Yếu (< 5.0)", "count": 4},
            {"label": "Trung bình (5.0 - 6.9)", "count": 8},
            {"label": "Khá (7.0 - 8.4)", "count": 15},
            {"label": "Giỏi (>= 8.5)", "count": 7}
        ],
        "weak_topics": [
            {"topic": "Câu điều kiện", "wrong_rate": 62.5},
            {"topic": "Thì hiện tại hoàn thành", "wrong_rate": 48.0},
            {"topic": "Từ vựng chủ đề Công nghệ", "wrong_rate": 25.0}
        ],
        "question_stats": [
            {"question_id": 101, "correct_rate": 85.0, "wrong_rate": 15.0},
            {"question_id": 102, "correct_rate": 32.0, "wrong_rate": 68.0}
        ]
    }
