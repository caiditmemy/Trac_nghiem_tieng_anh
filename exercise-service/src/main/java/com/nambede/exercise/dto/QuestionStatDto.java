package com.nambede.exercise.dto;

import java.util.UUID;

public record QuestionStatDto(
    UUID questionId,
    long totalAttempts,
    long correctCount,
    double correctRate
) {}
