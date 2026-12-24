import React from "react";

export interface QuestionStat {
  questionId: string;
  content?: string;
  totalAttempts: number;
  correctCount: number;
  correctRate: number;
}

export interface ClassAnalyticsData {
  classId: string;
  exerciseId: string;
  totalSubmissions: number;
  excellentCount: number; // >= 8.5
  goodCount: number;      // 7.0 - 8.49
  averageCount: number;   // 5.0 - 6.99
  weakCount: number;      // < 5.0
  passRate: number;
  hardestQuestions: QuestionStat[];
}

interface Props {
  data: ClassAnalyticsData;
}

export const ClassAnalytics: React.FC<Props> = ({ data }) => {
  const total = Math.max(data.totalSubmissions, 1);
  const distribution = [
    { label: "Giỏi (>= 8.5)", count: data.excellentCount, color: "#16a34a" },
    { label: "Khá (7.0 - 8.4)", count: data.goodCount, color: "#2563eb" },
    { label: "Trung bình (5.0 - 6.9)", count: data.averageCount, color: "#d97706" },
    { label: "Yếu (< 5.0)", count: data.weakCount, color: "#dc2626" },
  ];

  return (
    <div style={{ padding: 20, fontFamily: "system-ui, sans-serif", maxWidth: 900 }}>
      <h2>Phân tích kết quả lớp học</h2>
      <p>
        Tổng lượt nộp: <strong>{data.totalSubmissions}</strong> | Tỉ lệ đạt:{" "}
        <strong>{data.passRate.toFixed(1)}%</strong>
      </p>

      <div style={{ display: "grid", gap: 12, marginTop: 16 }}>
        {distribution.map((item) => {
          const pct = (item.count / total) * 100;
          return (
            <div key={item.label}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 14 }}>
                <span>{item.label}</span>
                <span>
                  {item.count} SV ({pct.toFixed(1)}%)
                </span>
              </div>
              <div style={{ background: "#e5e7eb", borderRadius: 6, height: 12, marginTop: 4 }}>
                <div
                  style={{
                    width: `${pct}%`,
                    background: item.color,
                    height: "100%",
                    borderRadius: 6,
                  }}
                />
              </div>
            </div>
          );
        })}
      </div>

      <h3 style={{ marginTop: 28 }}>Các câu hỏi lớp hay sai nhất</h3>
      <table style={{ width: "100%", borderCollapse: "collapse", marginTop: 8 }}>
        <thead>
          <tr style={{ textAlign: "left", borderBottom: "2px solid #d1d5db" }}>
            <th style={{ padding: 8 }}>Mã câu hỏi</th>
            <th style={{ padding: 8 }}>Lượt trả lời</th>
            <th style={{ padding: 8 }}>Trả lời đúng</th>
            <th style={{ padding: 8 }}>Tỉ lệ đúng</th>
          </tr>
        </thead>
        <tbody>
          {data.hardestQuestions.map((q) => (
            <tr key={q.questionId} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={{ padding: 8 }}>{q.questionId}</td>
              <td style={{ padding: 8 }}>{q.totalAttempts}</td>
              <td style={{ padding: 8 }}>{q.correctCount}</td>
              <td
                style={{
                  padding: 8,
                  fontWeight: 600,
                  color: q.correctRate < 50 ? "#dc2626" : q.correctRate < 70 ? "#d97706" : "#16a34a",
                }}
              >
                {q.correctRate.toFixed(1)}%
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
