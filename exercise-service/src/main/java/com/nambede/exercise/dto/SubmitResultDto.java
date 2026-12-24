package com.nambede.exercise.dto;

import java.math.BigDecimal;

public record SubmitResultDto(
    BigDecimal score,
    boolean passed,
    String nextAction, // UNLOCK_ADVANCED | UNLOCK_NEXT_UNIT | GENERATE_REMEDIAL
    int attemptNumber
) {}
