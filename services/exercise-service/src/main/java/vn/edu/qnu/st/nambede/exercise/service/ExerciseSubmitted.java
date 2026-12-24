package vn.edu.qnu.st.nambede.exercise.service;

import java.math.BigDecimal;
import java.time.Instant;

/**
 * Data of the {@code exercise.submitted} event. It carries everything consumers need, so they never have to call
 * this service back (Learning Service used to read the submission again before adding points).
 */
public record ExerciseSubmitted(Long submissionId, Long exerciseId, String exerciseTitle, Long classId, Long studentId,
        int correctCount, int questionCount, BigDecimal score, Instant submittedAt) {
}
