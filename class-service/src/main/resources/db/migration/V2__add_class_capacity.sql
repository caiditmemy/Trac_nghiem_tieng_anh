-- Điều phối sĩ số mở lớp cho Admin
ALTER TABLE classes
    ADD COLUMN min_students INT NOT NULL DEFAULT 15,
    ADD COLUMN max_students INT NOT NULL DEFAULT 40,
    ADD COLUMN status VARCHAR(20) NOT NULL DEFAULT 'OPEN'; -- OPEN, FULL, BELOW_MIN, CLOSED
