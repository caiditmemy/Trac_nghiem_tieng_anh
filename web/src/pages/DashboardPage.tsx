import { BookOpenCheck, ChevronRight, ClipboardList, Dumbbell, Flame, GraduationCap, School, Star, UserCheck, Users } from "lucide-react"
import { useEffect, useState, type ReactNode } from "react"
import { Link } from "react-router"

import { ClassCode } from "@/components/common/ClassCode"
import { EmptyState } from "@/components/common/EmptyState"
import { ErrorState } from "@/components/common/ErrorState"
import { PageHeader } from "@/components/common/PageHeader"
import { StatCard } from "@/components/common/StatCard"
import { StatusBadge } from "@/components/common/StatusBadge"
import { SubmittedProgress } from "@/components/common/SubmittedProgress"
import { UserAvatar } from "@/components/common/UserAvatar"
import { buttonVariants } from "@/components/ui/button"
import { Card, CardAction, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { api, errorText } from "@/lib/api"
import { useAuth } from "@/lib/auth"
import { classApi } from "@/lib/classes"
import { EXERCISE_STATUS_META, exerciseApi, formatDateTime, pendingExercises, timeLeft } from "@/lib/exercises"
import { formatDate, formatNumber } from "@/lib/format"
import { ACCOUNT_TYPE_META, ROLE_META } from "@/lib/labels"
import { questionApi } from "@/lib/questions"
import type { ClassInfo, ExerciseSummary, StudentDashboard, User } from "@/types"

export function DashboardPage() {
  const { user } = useAuth()
  if (!user) return null
  if (user.role === "ADMIN") return <AdminDashboard />
  if (user.role === "TEACHER") return <TeacherDashboard user={user} />
  return <StudentHome user={user} />
}

/** Loads data once; `reload()` tries again after an error. Pass a function defined outside the component. */
function useLoad<T>(load: () => Promise<T>) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let cancelled = false
    load()
      .then((result) => {
        if (cancelled) return
        setData(result)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(errorText(err))
      })
    return () => {
      cancelled = true
    }
  }, [load, version])

  return { data, error, reload: () => setVersion((value) => value + 1) }
}

function StatsSkeleton({ count }: { count: number }) {
  return (
    <div className={count === 4 ? "grid gap-4 sm:grid-cols-2 xl:grid-cols-4" : "grid gap-4 sm:grid-cols-3"} aria-busy="true">
      {Array.from({ length: count }, (_, index) => (
        <div key={index} className="space-y-3 rounded-xl bg-card p-4 ring-1 ring-foreground/10">
          <div className="flex items-center justify-between">
            <Skeleton className="h-4 w-28" />
            <Skeleton className="size-9 rounded-lg" />
          </div>
          <Skeleton className="h-7 w-20" />
          <Skeleton className="h-3 w-32" />
        </div>
      ))}
    </div>
  )
}

// Loaders live outside the components so their identity never changes between renders
const loadAdminData = () => Promise.all([api<User[]>("/users"), classApi.list()])
const loadStudentSummary = () => api<StudentDashboard>("/dashboard/student")
// Exercises are optional on the dashboards: when Exercise Service is down the rest still shows
const loadTeacherData = () => Promise.all([classApi.list(), questionApi.list({ mine: true }), exerciseApi.list().catch(() => null)])
const loadMyExercises = () => exerciseApi.list()

/* ------------------------------------------------------------------ Admin */

function AdminDashboard() {
  const { data, error, reload } = useLoad(loadAdminData)
  const users = data?.[0] ?? []
  const classes = data?.[1] ?? []
  const count = (predicate: (user: User) => boolean) => users.filter(predicate).length
  const enrolments = classes.reduce((sum, item) => sum + item.studentCount, 0)

  return (
    <div className="space-y-6">
      <PageHeader
        title="Bảng điều khiển"
        description="Tổng quan người dùng và lớp học của hệ thống NamBeDe."
        actions={
          <Link to="/users" className={buttonVariants({ variant: "outline", size: "sm" })}>
            <Users />
            Quản lý người dùng
          </Link>
        }
      />

      {error ? (
        <ErrorState title="Không tải được số liệu tổng quan" message={error} onRetry={reload} />
      ) : !data ? (
        <StatsSkeleton count={4} />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              title="Người dùng"
              value={formatNumber(users.length)}
              icon={<Users />}
              accent="violet"
              hint={`${formatNumber(count((u) => u.status === "LOCKED"))} tài khoản đang bị khóa`}
            />
            <StatCard
              title="Giảng viên"
              value={formatNumber(count((u) => u.role === "TEACHER"))}
              icon={<UserCheck />}
              accent="blue"
              hint="Do quản trị viên tạo tài khoản"
            />
            <StatCard
              title="Sinh viên"
              value={formatNumber(count((u) => u.role === "STUDENT"))}
              icon={<GraduationCap />}
              accent="teal"
              hint={`${formatNumber(count((u) => u.role === "STUDENT" && u.accountType === "VIP"))} tài khoản VIP`}
            />
            <StatCard
              title="Lớp học"
              value={formatNumber(classes.length)}
              icon={<School />}
              accent="amber"
              hint={`${formatNumber(enrolments)} lượt sinh viên tham gia`}
            />
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            <Card>
              <CardHeader className="border-b">
                <CardTitle>Người dùng mới</CardTitle>
              </CardHeader>
              <CardContent className="divide-y divide-border">
                {[...users]
                  .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
                  .slice(0, 5)
                  .map((item) => (
                    <div key={item.id} className="flex items-center gap-3 py-2.5 first:pt-0 last:pb-0">
                      <UserAvatar name={item.fullName} />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium">{item.fullName}</p>
                        <p className="truncate text-xs text-muted-foreground">{item.email}</p>
                      </div>
                      <StatusBadge meta={ROLE_META[item.role]} />
                    </div>
                  ))}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="border-b">
                <CardTitle>Lớp học gần đây</CardTitle>
              </CardHeader>
              <CardContent className="divide-y divide-border">
                {classes.length === 0 ? (
                  <EmptyState icon={<School />} title="Chưa có lớp nào" description="Lớp do giảng viên tạo sẽ hiện ở đây." />
                ) : (
                  classes.slice(0, 5).map((item) => (
                    <Link
                      key={item.id}
                      to={`/classes/${item.id}`}
                      className="-mx-2 flex items-center gap-3 rounded-lg px-2 py-2.5 transition-colors first:mt-0 hover:bg-muted/60"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium">{item.name}</p>
                        <p className="truncate text-xs text-muted-foreground">{item.teacherName ?? `Giảng viên #${item.teacherId}`}</p>
                      </div>
                      <span className="text-xs text-muted-foreground tabular-nums">{formatNumber(item.studentCount)} SV</span>
                      <ChevronRight className="size-4 text-muted-foreground" />
                    </Link>
                  ))
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  )
}

/* ---------------------------------------------------------------- Teacher */

function TeacherDashboard({ user }: { user: User }) {
  const { data, error, reload } = useLoad(loadTeacherData)
  const classes = data?.[0]
  const myQuestions = data?.[1] ?? []
  const exercises = data?.[2] ?? null
  const students = (classes ?? []).reduce((sum, item) => sum + item.studentCount, 0)
  const openExercises = (exercises ?? []).filter((item) => !item.overdue)

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Chào ${user.fullName}`}
        documentTitle="Tổng quan"
        description="Quản lý lớp học và theo dõi sinh viên của bạn."
        actions={
          <>
            <Link to="/classes" className={buttonVariants({ variant: "outline", size: "sm" })}>
              <School />
              Lớp học của tôi
            </Link>
            <Link to="/exercises/new" className={buttonVariants({ size: "sm" })}>
              <ClipboardList />
              Giao bài tập
            </Link>
          </>
        }
      />

      {error ? (
        <ErrorState title="Không tải được lớp học" message={error} onRetry={reload} />
      ) : !classes ? (
        <StatsSkeleton count={4} />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard title="Lớp đang dạy" value={formatNumber(classes.length)} icon={<School />} accent="blue" hint="Lớp do bạn tạo" />
            <StatCard title="Sinh viên" value={formatNumber(students)} icon={<GraduationCap />} accent="teal" hint="Tổng số sinh viên trong các lớp" />
            <StatCard
              title="Bài tập đã giao"
              value={exercises ? formatNumber(exercises.length) : "—"}
              icon={<ClipboardList />}
              accent="amber"
              hint={exercises ? `${formatNumber(openExercises.length)} bài còn hạn nộp` : "Chưa có dữ liệu"}
            />
            <StatCard
              title="Câu hỏi đã soạn"
              value={formatNumber(myQuestions.length)}
              icon={<BookOpenCheck />}
              accent="violet"
              hint={
                <Link to="/questions" className="font-medium text-foreground hover:underline">
                  Mở ngân hàng câu hỏi
                </Link>
              }
            />
          </div>
          <div className="grid gap-4 xl:grid-cols-2">
            <OpenExercisesCard exercises={exercises} />
            <ClassListCard
              title="Lớp học của tôi"
              classes={classes}
              empty={
                <EmptyState
                  icon={<School />}
                  title="Bạn chưa có lớp nào"
                  description="Tạo lớp rồi gửi mã lớp cho sinh viên để các em tham gia."
                  action={
                    <Link to="/classes" className={buttonVariants({ size: "sm" })}>
                      Tạo lớp đầu tiên
                    </Link>
                  }
                />
              }
              showCode
            />
          </div>
        </>
      )}
    </div>
  )
}

/* ---------------------------------------------------------------- Student */

function StudentHome({ user }: { user: User }) {
  const summary = useLoad(loadStudentSummary)
  const classes = useLoad(classApi.list)
  const exercises = useLoad(loadMyExercises)
  const data = summary.data
  const missing = "Chưa có dữ liệu"

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Chào ${user.fullName}`}
        documentTitle="Tổng quan"
        description={
          <span className="inline-flex flex-wrap items-center gap-2">
            Sinh viên Trường Đại học Quy Nhơn
            <StatusBadge meta={ACCOUNT_TYPE_META[user.accountType]} />
          </span>
        }
        actions={
          <Link to="/practice" className={buttonVariants({ size: "sm" })}>
            <Dumbbell />
            Luyện tập
          </Link>
        }
      />

      {summary.error ? (
        <ErrorState title="Không tải được tiến độ học tập" message={summary.error} onRetry={summary.reload} />
      ) : !data ? (
        <StatsSkeleton count={4} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard title="Lớp học" value={data.classes ?? "—"} icon={<School />} accent="blue" hint={data.classes === null ? missing : "Lớp bạn đã tham gia"} />
          <StatCard
            title="Bài tập chưa làm"
            value={data.pendingExercises ?? "—"}
            icon={<ClipboardList />}
            accent="amber"
            hint={
              data.pendingExercises === null ? (
                missing
              ) : (
                <Link to="/exercises" className="font-medium text-foreground hover:underline">
                  Xem bài tập
                </Link>
              )
            }
          />
          <StatCard
            title="Chuỗi ngày học"
            value={data.streak === null ? "—" : `${data.streak} ngày`}
            icon={<Flame />}
            accent="rose"
            hint={data.streak === null ? missing : "Ngày học liên tiếp"}
          />
          <StatCard
            title="Điểm hoạt động"
            value={data.points === null ? "—" : formatNumber(data.points)}
            icon={<Star />}
            accent="emerald"
            hint={
              data.points === null ? (
                missing
              ) : (
                <Link to="/ranking" className="font-medium text-foreground hover:underline">
                  {data.weeklyRank ? `Hạng ${data.weeklyRank} tuần này` : "Chưa có điểm tuần này"}
                </Link>
              )
            }
          />
        </div>
      )}

      <div className="grid gap-4 xl:grid-cols-2">
        {exercises.error ? (
          <ErrorState title="Không tải được bài tập" message={exercises.error} onRetry={exercises.reload} />
        ) : exercises.data ? (
          <TodoExercisesCard exercises={exercises.data} />
        ) : null}

        {classes.error ? (
          <ErrorState title="Không tải được lớp học" message={classes.error} onRetry={classes.reload} />
        ) : classes.data ? (
          <ClassListCard
            title="Lớp của tôi"
            classes={classes.data}
            empty={
              <EmptyState
                icon={<School />}
                title="Bạn chưa tham gia lớp nào"
                description="Nhập mã lớp do giảng viên gửi để tham gia."
                action={
                  <Link to="/classes" className={buttonVariants({ size: "sm" })}>
                    Tham gia lớp
                  </Link>
                }
              />
            }
          />
        ) : null}
      </div>
    </div>
  )
}

/* ----------------------------------------------------------------- Shared */

/** Lecturer: exercises still open, soonest due first, with how many students have submitted. */
function OpenExercisesCard({ exercises }: { exercises: ExerciseSummary[] | null }) {
  const open = (exercises ?? []).filter((item) => !item.overdue).sort((a, b) => a.dueAt.localeCompare(b.dueAt))
  return (
    <Card>
      <CardHeader className="border-b">
        <CardTitle>Bài tập đang mở</CardTitle>
        <CardAction>
          <Link to="/exercises" className={buttonVariants({ variant: "ghost", size: "xs" })}>
            Xem tất cả
          </Link>
        </CardAction>
      </CardHeader>
      <CardContent>
        {exercises === null ? (
          <p className="text-sm text-muted-foreground">Không tải được bài tập, Exercise Service có thể đang tạm dừng.</p>
        ) : open.length === 0 ? (
          <EmptyState
            icon={<ClipboardList />}
            title="Không có bài tập đang mở"
            description="Chọn câu hỏi trong ngân hàng và giao bài cho lớp."
            action={
              <Link to="/exercises/new" className={buttonVariants({ size: "sm" })}>
                Giao bài tập
              </Link>
            }
          />
        ) : (
          <div className="divide-y divide-border">
            {open.slice(0, 5).map((item) => (
              <Link
                key={item.id}
                to={`/exercises/${item.id}`}
                className="-mx-2 flex items-center gap-3 rounded-lg px-2 py-2.5 transition-colors hover:bg-muted/60"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{item.title}</p>
                  <p className="truncate text-xs text-muted-foreground">
                    {item.className ?? `Lớp #${item.classId}`} · {timeLeft(item.dueAt)}
                  </p>
                </div>
                <span className="text-xs text-muted-foreground">
                  <SubmittedProgress submitted={item.submittedCount ?? 0} total={item.studentCount} />
                </span>
                <ChevronRight className="size-4 shrink-0 text-muted-foreground" />
              </Link>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

/** Student: exercises still to do before their due date. */
function TodoExercisesCard({ exercises }: { exercises: ExerciseSummary[] }) {
  const todo = pendingExercises(exercises)
  return (
    <Card>
      <CardHeader className="border-b">
        <CardTitle>Bài tập cần làm</CardTitle>
        <CardAction>
          <Link to="/exercises" className={buttonVariants({ variant: "ghost", size: "xs" })}>
            Xem tất cả
          </Link>
        </CardAction>
      </CardHeader>
      <CardContent>
        {todo.length === 0 ? (
          <EmptyState
            icon={<ClipboardList />}
            title="Không có bài tập cần làm"
            description={exercises.length === 0 ? "Bài tập giảng viên giao cho lớp của bạn sẽ hiện ở đây." : "Bạn đã làm hết bài tập đang mở."}
          />
        ) : (
          <div className="divide-y divide-border">
            {todo.slice(0, 5).map((item) => (
              <div key={item.id} className="flex flex-wrap items-center gap-3 py-3 first:pt-0 last:pb-0">
                <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300">
                  <ClipboardList className="size-4" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{item.title}</p>
                  <p className="truncate text-xs text-muted-foreground">
                    {item.className ?? `Lớp #${item.classId}`} · hạn {formatDateTime(item.dueAt)} · {timeLeft(item.dueAt)}
                  </p>
                </div>
                {item.myStatus === "IN_PROGRESS" ? <StatusBadge meta={EXERCISE_STATUS_META.IN_PROGRESS} /> : null}
                <Link to={`/exercises/${item.id}`} className={buttonVariants({ size: "sm" })}>
                  {item.myStatus === "IN_PROGRESS" ? "Làm tiếp" : "Làm bài"}
                </Link>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

function ClassListCard({ title, classes, empty, showCode = false }: { title: string; classes: ClassInfo[]; empty: ReactNode; showCode?: boolean }) {
  return (
    <Card>
      <CardHeader className="border-b">
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>
        {classes.length === 0 ? (
          empty
        ) : (
          <div className="divide-y divide-border">
            {classes.slice(0, 6).map((item) => (
              <div key={item.id} className="flex flex-wrap items-center gap-3 py-3 first:pt-0 last:pb-0">
                <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-blue-100 text-blue-700 dark:bg-blue-500/15 dark:text-blue-300">
                  <School className="size-4" />
                </span>
                <div className="min-w-0 flex-1">
                  {showCode ? (
                    <Link to={`/classes/${item.id}`} className="block truncate text-sm font-medium hover:underline">
                      {item.name}
                    </Link>
                  ) : (
                    <p className="truncate text-sm font-medium">{item.name}</p>
                  )}
                  <p className="truncate text-xs text-muted-foreground">
                    {showCode ? `Tạo ngày ${formatDate(item.createdAt)}` : `Giảng viên: ${item.teacherName ?? "chưa lấy được tên"}`}
                  </p>
                </div>
                {showCode ? <ClassCode code={item.code} /> : null}
                <span className="w-16 text-right text-xs text-muted-foreground tabular-nums">{formatNumber(item.studentCount)} SV</span>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
