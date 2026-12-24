package com.nambede.exercise.service;

import com.nambede.exercise.dto.SubmitResultDto;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;

@Service
public class ExerciseAdaptiveService {

    /**
     * Xác định luồng học tập tiếp theo sau khi chấm điểm:
     * - Lần 1 >= 9.0 -> Mở khóa bài Nâng cao (UNLOCK_ADVANCED)
     * - >= passScore (mặc định 7.0) -> Qua bài tiếp theo (UNLOCK_NEXT_UNIT)
     * - < passScore -> Tạo bài tập bổ sung từ câu sai (GENERATE_REMEDIAL)
     */
    public SubmitResultDto evaluateSubmission(BigDecimal score, BigDecimal passScore, int attemptNumber) {
        boolean passed = score.compareTo(passScore) >= 0;
        boolean isExcellent = score.compareTo(new BigDecimal("9.00")) >= 0;

        String nextAction;
        if (isExcellent && attemptNumber == 1) {
            nextAction = "UNLOCK_ADVANCED";
        } else if (passed) {
            nextAction = "UNLOCK_NEXT_UNIT";
        } else {
            nextAction = "GENERATE_REMEDIAL";
        }

        return new SubmitResultDto(score, passed, nextAction, attemptNumber);
    }
}
