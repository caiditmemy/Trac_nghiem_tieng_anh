-- Lộ trình học thích ứng: phân loại STANDARD / REMEDIAL / ADVANCED và ngưỡng qua bài
ALTER TABLE exercises
    ADD COLUMN exercise_type VARCHAR(20) NOT NULL DEFAULT 'STANDARD',
    ADD COLUMN pass_score NUMERIC(4,2) NOT NULL DEFAULT 7.00,
    ADD COLUMN max_attempts INT NOT NULL DEFAULT 3,
    ADD COLUMN parent_exercise_id UUID NULL;

ALTER TABLE submissions
    ADD COLUMN passed BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN attempt_number INT NOT NULL DEFAULT 1;
