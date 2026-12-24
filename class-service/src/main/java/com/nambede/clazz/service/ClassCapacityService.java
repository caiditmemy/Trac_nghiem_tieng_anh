package com.nambede.clazz.service;

import com.nambede.clazz.dto.UpdateCapacityRequest;
import org.springframework.stereotype.Service;
import java.util.UUID;

@Service
public class ClassCapacityService {

    /**
     * Kiểm tra sĩ số trước khi cho sinh viên tham gia lớp.
     * - Nếu lớp != OPEN -> từ chối
     * - Nếu đạt maxStudents -> cập nhật status = FULL và từ chối
     */
    public String evaluateStatusAfterJoin(int currentCount, int minStudents, int maxStudents) {
        int nextCount = currentCount + 1;
        if (nextCount >= maxStudents) {
            return "FULL";
        }
        if (nextCount < minStudents) {
            return "BELOW_MIN";
        }
        return "OPEN";
    }

    public void validateCapacityRequest(UpdateCapacityRequest req) {
        if (req.minStudents() < 1 || req.maxStudents() < req.minStudents()) {
            throw new IllegalArgumentException("Sĩ số tối thiểu/tối đa không hợp lệ");
        }
        if (!req.status().matches("OPEN|FULL|BELOW_MIN|CLOSED")) {
            throw new IllegalArgumentException("Trạng thái lớp không hợp lệ");
        }
    }

    public record CapacitySummary(UUID classId, int currentCount, int minStudents, int maxStudents, String status) {}
}
