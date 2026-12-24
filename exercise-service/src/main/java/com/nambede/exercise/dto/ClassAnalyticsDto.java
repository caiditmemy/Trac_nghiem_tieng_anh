package com.nambede.exercise.dto;

import java.util.List;
import java.util.UUID;

public record ClassAnalyticsDto(
    UUID classId,
    UUID exerciseId,
    long totalSubmissions,
    long excellentCount, // >= 8.5
    long goodCount,      // 7.0 - 8.49
    long averageCount,   // 5.0 - 6.99
    long weakCount,      // < 5.0
    double passRate,
    List<QuestionStatDto> hardestQuestions
) {}
