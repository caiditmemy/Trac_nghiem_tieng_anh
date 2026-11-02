import { BookOpenCheck, ClipboardList, School, Trophy } from "lucide-react"

import { ComingSoonCards, type ComingSoonItem } from "@/components/common/ComingSoonCards"
import { PageHeader } from "@/components/common/PageHeader"
import { StatusBadge } from "@/components/common/StatusBadge"
import { useAuth } from "@/lib/auth"
import { ACCOUNT_TYPE_META, ROLE_META } from "@/lib/labels"

const COMING_SOON: ComingSoonItem[] = [
  { title: "Lớp của tôi", sprint: "Sprint 2", description: "Vào lớp bằng mã lớp do giáo viên cung cấp.", icon: <School /> },
  { title: "Bài tập cần làm", sprint: "Sprint 2", description: "Làm bài và nộp bài đúng hạn.", icon: <ClipboardList /> },
  { title: "Luyện tập", sprint: "Sprint 3", description: "Luyện tập theo chủ đề, chuỗi ngày học.", icon: <BookOpenCheck /> },
  { title: "Từ vựng và xếp hạng", sprint: "Sprint 3", description: "Sổ từ vựng và bảng xếp hạng tuần.", icon: <Trophy /> },
]

/** /student: greeting and role; the learning features arrive in Sprint 2 and 3. */
export function StudentDashboardPage() {
  const { user } = useAuth()
  if (!user) return null

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Chào ${user.fullName}`}
        documentTitle="Tổng quan sinh viên"
        description={
          <span className="inline-flex flex-wrap items-center gap-2">
            Trường Đại học Quy Nhơn
            <StatusBadge meta={ROLE_META[user.role]} />
            <StatusBadge meta={ACCOUNT_TYPE_META[user.accountType]} />
          </span>
        }
      />
      <ComingSoonCards items={COMING_SOON} />
    </div>
  )
}
