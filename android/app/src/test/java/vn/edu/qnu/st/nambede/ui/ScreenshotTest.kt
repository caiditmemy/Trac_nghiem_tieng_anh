package vn.edu.qnu.st.nambede.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import app.cash.paparazzi.DeviceConfig
import app.cash.paparazzi.Paparazzi
import java.time.Instant
import org.junit.Rule
import org.junit.Test
import vn.edu.qnu.st.nambede.data.AppNotification
import vn.edu.qnu.st.nambede.data.ClassInfo
import vn.edu.qnu.st.nambede.data.DashboardStudent
import vn.edu.qnu.st.nambede.data.ExerciseSummary
import vn.edu.qnu.st.nambede.data.Inbox
import vn.edu.qnu.st.nambede.data.PointEntry
import vn.edu.qnu.st.nambede.data.PracticeLimit
import vn.edu.qnu.st.nambede.data.PracticeRound
import vn.edu.qnu.st.nambede.data.Question
import vn.edu.qnu.st.nambede.data.RankingEntry
import vn.edu.qnu.st.nambede.data.RankingMe
import vn.edu.qnu.st.nambede.data.Streak
import vn.edu.qnu.st.nambede.data.StudentDashboard
import vn.edu.qnu.st.nambede.data.Submission
import vn.edu.qnu.st.nambede.data.Topic
import vn.edu.qnu.st.nambede.data.User
import vn.edu.qnu.st.nambede.data.Vocabulary
import vn.edu.qnu.st.nambede.data.WeeklyRanking
import vn.edu.qnu.st.nambede.ui.common.Remote
import vn.edu.qnu.st.nambede.ui.exercises.ExercisesContent
import vn.edu.qnu.st.nambede.ui.exercises.TakeExerciseContent
import vn.edu.qnu.st.nambede.ui.exercises.TakeExerciseState
import vn.edu.qnu.st.nambede.ui.home.HomeContent
import vn.edu.qnu.st.nambede.ui.home.HomeData
import vn.edu.qnu.st.nambede.ui.login.LoginContent
import vn.edu.qnu.st.nambede.ui.notifications.NotificationsContent
import vn.edu.qnu.st.nambede.ui.practice.PracticeContent
import vn.edu.qnu.st.nambede.ui.practice.PracticeRoundContent
import vn.edu.qnu.st.nambede.ui.practice.PracticeRoundState
import vn.edu.qnu.st.nambede.ui.practice.PracticeSetup
import vn.edu.qnu.st.nambede.ui.profile.ProfileContent
import vn.edu.qnu.st.nambede.ui.ranking.RankingContent
import vn.edu.qnu.st.nambede.ui.vocabulary.VocabularyContent
import vn.edu.qnu.st.nambede.ui.theme.NamBeDeTheme

/**
 * Renders each screen with sample data (the same as the demo data) without a device:
 * ./gradlew recordPaparazziDebug writes the pictures to app/src/test/snapshots/images.
 */
class ScreenshotTest {

    @get:Rule
    val paparazzi = Paparazzi(deviceConfig = DeviceConfig.PIXEL_5, theme = "android:Theme.Material.Light.NoActionBar")

    private val now = Instant.parse("2026-10-01T03:00:00Z")
    private val student = User(2, "student1@nambede.local", "Nguyễn Văn A", "STUDENT", "ACTIVE", "FREE")
    private val present = Question(101, 1, "She ___ to school every day.", "go", "goes", "gone", "going")
    private val past = Question(102, 2, "Last summer we ___ to Quy Nhon beach.", "go", "goes", "went", "gone")

    private fun shot(name: String, dark: Boolean = false, content: @Composable () -> Unit) {
        paparazzi.snapshot(name) {
            NamBeDeTheme(darkTheme = dark) {
                Surface(color = MaterialTheme.colorScheme.background) { content() }
            }
        }
    }

    private val home = HomeData(
        StudentDashboard(DashboardStudent(2, "Nguyễn Văn A", "student1@nambede.local", "FREE"), classes = 1, pendingExercises = 1, streak = 3, points = 32, weeklyRank = 1),
        listOf(ClassInfo(1, "Tiếng Anh 10A1", "JHAAQ3", teacherName = "Trần Thị B", studentCount = 1)),
    )

    @Test
    fun login() = shot("login") {
        LoginContent("student1@nambede.local", "secret", loading = false, error = "Email hoặc mật khẩu không đúng.", onEmailChange = {}, onPasswordChange = {}, onSubmit = {})
    }

    @Test
    fun home() = shot("home") { HomeContent(student, Remote(home, loading = false), onRefresh = {}, onOpenExercises = {}, onJoinClick = {}) }

    @Test
    fun homeDark() = shot("home-dark", dark = true) { HomeContent(student, Remote(home, loading = false), onRefresh = {}, onOpenExercises = {}, onJoinClick = {}) }

    @Test
    fun exercises() = shot("exercises") {
        val list = listOf(
            ExerciseSummary(3, 1, "Tiếng Anh 10A1", "Bài 3: Luyện thêm", null, "2026-10-04T03:00:00Z", false, 1, "NOT_STARTED"),
            ExerciseSummary(5, 1, "Tiếng Anh 10A1", "Bài 2: Ôn tập thì", null, "2026-10-08T16:59:00Z", false, 3, "SUBMITTED", 6.67),
            ExerciseSummary(2, 1, "Tiếng Anh 10A1", "Bài 1: Thì hiện tại và quá khứ", null, "2026-09-30T07:45:00Z", true, 3, "IN_PROGRESS"),
        )
        ExercisesContent(Remote(list, loading = false), onRefresh = {}, onOpen = {}, now = now)
    }

    @Test
    fun takeExercise() = shot("take-exercise") {
        val submission = Submission(9, 3, "Bài 3: Luyện thêm", null, "2026-10-04T03:00:00Z", "IN_PROGRESS", questionCount = 2,
            questions = listOf(present.copy(chosenOption = "B"), past))
        TakeExerciseContent(TakeExerciseState(submission = submission, loading = false), onPick = { _, _ -> }, onSubmit = {}, onRetry = {}, now = now)
    }

    @Test
    fun exerciseResult() = shot("exercise-result") {
        val submission = Submission(
            9, 3, "Bài 2: Ôn tập thì", null, "2026-10-08T16:59:00Z", "SUBMITTED", submittedAt = "2026-10-01T03:20:00Z", score = 5.0, correctCount = 1, questionCount = 2,
            questions = listOf(
                present.copy(chosenOption = "B", correctOption = "B", correct = true, explanation = "Chủ ngữ số ít: động từ thêm -es."),
                past.copy(chosenOption = "A", correctOption = "C", correct = false, explanation = "Last summer là mốc quá khứ nên dùng went."),
            ),
        )
        TakeExerciseContent(TakeExerciseState(submission = submission, loading = false), onPick = { _, _ -> }, onSubmit = {}, onRetry = {})
    }

    @Test
    fun practice() = shot("practice") {
        val setup = PracticeSetup(
            PracticeLimit("FREE", 20, true),
            listOf(Topic(1, "Thì hiện tại đơn", 1), Topic(2, "Thì quá khứ đơn", 3)),
            listOf(PracticeRound(2, "TOPIC", "Thì quá khứ đơn", "SUBMITTED", 2, 1, 5.0, 11, "2026-10-01T02:38:00Z")),
        )
        PracticeContent(Remote(setup, loading = false), mode = "TOPIC", topicId = 2, count = 10, starting = false, startError = null,
            onModeChange = {}, onTopicChange = {}, onCountChange = {}, onStart = {}, onRefresh = {}, onOpenRound = {})
    }

    @Test
    fun practiceResult() = shot("practice-result") {
        val round = PracticeRound(
            2, "TOPIC", "Thì quá khứ đơn", "SUBMITTED", 1, 1, 10.0, 11, "2026-10-01T02:38:00Z", "2026-10-01T02:40:00Z",
            questions = listOf(past.copy(position = 1, chosenOption = "C", correctOption = "C", correct = true, explanation = "Last summer là mốc quá khứ nên dùng went.")),
            totalPoints = 32,
            streak = Streak(currentStreak = 3, longestStreak = 5, activeToday = true),
        )
        PracticeRoundContent(PracticeRoundState(round = round, loading = false), onPick = { _, _ -> }, onSubmit = {}, onRetry = {}, onNewRound = {})
    }

    @Test
    fun vocabulary() = shot("vocabulary") {
        val words = listOf(
            Vocabulary(3, "diligent", "chăm chỉ, siêng năng", "She is a diligent student."),
            Vocabulary(2, "campus", "khuôn viên trường"),
            Vocabulary(1, "persevere", "kiên trì", "Persevere and you will succeed."),
        )
        VocabularyContent(Remote(words, loading = false), search = "", onSearchChange = {}, hideMeanings = true, onToggleHide = {},
            revealed = setOf(3L), onReveal = {}, onAdd = {}, onEdit = {}, onDelete = {}, onRefresh = {})
    }

    @Test
    fun profile() = shot("profile") {
        ProfileContent(student, name = student.fullName, onNameChange = {}, savingName = false, nameError = null, onSaveName = {},
            current = "Student@123", next = "12345", confirm = "12345", onCurrentChange = {}, onNextChange = {}, onConfirmChange = {},
            savingPassword = false, passwordError = "Mật khẩu mới phải có ít nhất 6 ký tự.", onChangePassword = {}, onLogout = {})
    }

    @Test
    fun ranking() = shot("ranking") {
        val ranking = WeeklyRanking(
            "2026-09-28", "2026-10-04",
            listOf(RankingEntry(1, 2, "Nguyễn Văn A", 32), RankingEntry(2, 5, "Phạm Thị D", 10), RankingEntry(2, 6, "Hoàng Văn E", 10)),
            RankingMe(1, 32, 32, listOf(PointEntry(21, "EXERCISE", "Bài 3: Luyện thêm", "2026-10-01T02:40:00Z"), PointEntry(11, "PRACTICE", "Thì quá khứ đơn", "2026-10-01T02:38:00Z"))),
        )
        RankingContent(Remote(ranking, loading = false), userId = 2, onRefresh = {})
    }

    @Test
    fun notifications() = shot("notifications") {
        val inbox = Inbox(
            2,
            listOf(
                AppNotification(3, "EXERCISE_DUE_SOON", "Sắp hết hạn: Bài 3: Luyện thêm", "Hạn nộp 10:00 04/10/2026, còn khoảng 7 giờ. Bạn chưa nộp bài này.", "/exercises/3", "2026-10-01T02:55:00Z", read = false),
                AppNotification(2, "EXERCISE_ASSIGNED", "Bài tập mới: Bài 3: Luyện thêm", "Lớp Tiếng Anh 10A1. Hạn nộp 10:00 04/10/2026.", "/exercises/3", "2026-09-30T23:00:00Z", read = false),
                AppNotification(1, "EXERCISE_ASSIGNED", "Bài tập mới: Bài 2: Ôn tập thì", "Lớp Tiếng Anh 10A1. Hạn nộp 23:59 08/10/2026.", "/exercises/5", "2026-09-28T03:00:00Z", read = true),
            ),
        )
        NotificationsContent(Remote(inbox, loading = false), onRefresh = {}, onOpen = {}, onReadAll = {}, now = now)
    }
}
