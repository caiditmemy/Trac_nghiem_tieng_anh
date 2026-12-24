package vn.edu.qnu.st.nambede.exercise.service;

import java.time.Instant;
import java.util.List;

/**
 * Data of the {@code exercise.assigned} event. {@code studentIds} are the students in the class at that moment:
 * Notification Service handles events without a user token, so it could not ask Class Service itself.
 */
public record ExerciseAssigned(Long exerciseId, String title, Long classId, String className, Long teacherId,
        Instant dueAt, List<Long> studentIds) {
}
