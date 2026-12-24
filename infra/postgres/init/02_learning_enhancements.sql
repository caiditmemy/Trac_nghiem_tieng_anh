-- ==========================================
-- 1. LỘ TRÌNH HỌC (LEARNING PATH) & NGƯỠNG ĐIỂM
-- ==========================================
CREATE TABLE IF NOT EXISTS learning_paths (
    id SERIAL PRIMARY KEY,
    course_id INT NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS learning_path_items (
    id SERIAL PRIMARY KEY,
    path_id INT NOT NULL REFERENCES learning_paths(id) ON DELETE CASCADE,
    exercise_id INT NOT NULL,
    order_index INT NOT NULL,
    pass_score NUMERIC(4,2) DEFAULT 7.00,        -- Điểm tối thiểu qua bài (vd: 7.0/10)
    excellent_score NUMERIC(4,2) DEFAULT 8.50,   -- Ngưỡng giỏi để mở bài nâng cao / skip
    weight NUMERIC(4,2) DEFAULT 1.00,            -- Trọng số tính điểm tổng kết lộ trình
    is_advanced BOOLEAN DEFAULT FALSE            -- TRUE = bài nâng cao cho SV giỏi
);

CREATE TABLE IF NOT EXISTS student_path_progress (
    id SERIAL PRIMARY KEY,
    student_id INT NOT NULL,
    path_item_id INT NOT NULL REFERENCES learning_path_items(id) ON DELETE CASCADE,
    best_score NUMERIC(4,2) DEFAULT 0.00,
    attempts_count INT DEFAULT 0,
    status VARCHAR(30) DEFAULT 'LOCKED',         -- LOCKED, UNLOCKED, NEEDS_REMEDIAL, PASSED, SKIPPED
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(student_id, path_item_id)
);

-- ==========================================
-- 2. BÀI TẬP BỔ SUNG (REMEDIAL) CHO SV YẾU
-- ==========================================
CREATE TABLE IF NOT EXISTS remedial_assignments (
    id SERIAL PRIMARY KEY,
    student_id INT NOT NULL,
    source_exercise_id INT NOT NULL,             -- Bài gốc SV làm chưa đạt
    weak_topic_tag VARCHAR(100) NOT NULL,        -- Dạng bài yếu (vd: "present_perfect")
    status VARCHAR(20) DEFAULT 'PENDING',        -- PENDING, COMPLETED
    score NUMERIC(4,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);

-- ==========================================
-- 3. ĐIỀU PHỐI LỚP HỌC & CHỐT ĐIỂM (ADMIN)
-- ==========================================
CREATE TABLE IF NOT EXISTS class_policies (
    class_id INT PRIMARY KEY,
    min_students INT DEFAULT 10,                 -- Tối thiểu để mở lớp
    max_students INT DEFAULT 40,                 -- Tối đa mỗi lớp
    enrollment_status VARCHAR(20) DEFAULT 'OPEN',-- PENDING, OPEN, FULL, MERGED, CLOSED
    grade_locked BOOLEAN DEFAULT FALSE,          -- Khóa/chốt bảng điểm
    locked_by INT,
    locked_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS grade_audit_logs (
    id SERIAL PRIMARY KEY,
    class_id INT NOT NULL,
    student_id INT NOT NULL,
    exercise_id INT NOT NULL,
    old_score NUMERIC(4,2),
    new_score NUMERIC(4,2),
    reason TEXT NOT NULL,
    changed_by INT NOT NULL,                     -- ID Admin thực hiện
    changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
