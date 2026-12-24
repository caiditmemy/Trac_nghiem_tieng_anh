package com.nambede.clazz.dto;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record UpdateCapacityRequest(
    @Min(1) int minStudents,
    @Min(1) int maxStudents,
    @NotBlank String status
) {}
