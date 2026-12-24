import React, { useEffect, useState } from "react";

interface AnalyticsData {
  average_score: number;
  pass_rate: number;
  score_distribution: { label: string; count: number }[];
  weak_topics: { topic: string; wrong_rate: number }[];
  question_stats: { question_id: number; correct_rate: number; wrong_rate: number }[];
}

export const TeacherClassAnalytics: React.FC<{ classId: number }> = ({ classId }) => {
  const [data, setData] = useState<AnalyticsData | null>(null);

  useEffect(() => {
    fetch(`/api/v1/learning-plus/teacher/classes/${classId}/analytics`)
      .then((res) => res.json())
      .then(setData)
      .catch(console.error);
  }, [classId]);

  if (!data) return <div className="p-4">Đang tải thống kê lớp...</div>;

  return (
    <div className="p-4 space-y-6 bg-white rounded-lg shadow">
      <div className="grid grid-cols-2 gap-4">
        <div className="p-4 bg-blue-50 rounded">
          <p className="text-sm text-gray-600">Điểm trung bình lớp</p>
          <p className="text-2xl font-bold text-blue-700">{data.average_score}/10</p>
        </div>
        <div className="p-4 bg-green-50 rounded">
          <p className="text-sm text-gray-600">Tỉ lệ đạt lộ trình</p>
          <p className="text-2xl font-bold text-green-700">{data.pass_rate}%</p>
        </div>
      </div>

      <div>
        <h3 className="font-semibold mb-2">Phổ điểm của lớp</h3>
        <div className="space-y-2">
          {data.score_distribution.map((item) => (
            <div key={item.label} className="flex items-center justify-between text-sm">
              <span>{item.label}</span>
              <span className="font-medium">{item.count} sinh viên</span>
            </div>
          ))}
        </div>
      </div>

      <div>
        <h3 className="font-semibold mb-2">Dạng bài lớp đang yếu</h3>
        <div className="space-y-2">
          {data.weak_topics.map((t) => (
            <div key={t.topic}>
              <div className="flex justify-between text-sm mb-1">
                <span>{t.topic}</span>
                <span className="text-red-600 font-medium">Sai {t.wrong_rate}%</span>
              </div>
              <div className="w-full bg-gray-200 rounded h-2">
                <div className="bg-red-500 h-2 rounded" style={{ width: `${t.wrong_rate}%` }} />
              </div>
            </div>
          ))}
        </div>
      </div>

      <div>
        <h3 className="font-semibold mb-2">Tỉ lệ đúng / sai theo từng câu</h3>
        <table className="w-full text-sm border">
          <thead className="bg-gray-100">
            <tr>
              <th className="p-2 border text-left">Mã câu hỏi</th>
              <th className="p-2 border text-center">Tỉ lệ đúng</th>
              <th className="p-2 border text-center">Tỉ lệ sai</th>
            </tr>
          </thead>
          <tbody>
            {data.question_stats.map((q) => (
              <tr key={q.question_id}>
                <td className="p-2 border">#{q.question_id}</td>
                <td className="p-2 border text-center text-green-600">{q.correct_rate}%</td>
                <td className="p-2 border text-center text-red-600">{q.wrong_rate}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
