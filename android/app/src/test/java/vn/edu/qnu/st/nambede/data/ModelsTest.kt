package vn.edu.qnu.st.nambede.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Test

/** The models read the gateway's real JSON (copied from responses), extra fields included. */
class ModelsTest {

    private val json = ApiClient.json

    @Test
    fun readsTheStudentDashboardBuiltByTheGateway() {
        val body = """{"student":{"id":5,"name":"Phạm Thị D","email":"student2@nambede.local","role":"STUDENT","accountType":"VIP"},
            "classes":1,"pendingExercises":0,"streak":1,"points":10,"weeklyRank":2}"""
        val dashboard = json.decodeFromString(StudentDashboard.serializer(), body)
        assertEquals("Phạm Thị D", dashboard.student.name)
        assertEquals(2, dashboard.weeklyRank)
    }

    @Test
    fun missingNumbersOfAServiceThatIsDownStayNull() {
        val body = """{"student":{"id":2,"name":"A","email":"a@x","role":"STUDENT","accountType":"FREE"},"classes":null,"pendingExercises":null,"streak":null,"points":null,"weeklyRank":null}"""
        val dashboard = json.decodeFromString(StudentDashboard.serializer(), body)
        assertNull(dashboard.streak)
        assertNull(dashboard.pendingExercises)
    }

    @Test
    fun readsAnExerciseAttemptWithHiddenAnswers() {
        val body = """{"id":6,"exerciseId":7,"exerciseTitle":"Bài 1","exerciseDescription":null,"dueAt":"2026-10-08T08:08:25Z","status":"IN_PROGRESS",
            "startedAt":"2026-10-01T08:08:25.845548Z","submittedAt":null,"score":null,"correctCount":null,"questionCount":1,
            "questions":[{"id":17,"position":1,"content":"She ___ to school every day.","optionA":"go","optionB":"goes","optionC":"gone","optionD":"going",
            "chosenOption":"B","correctOption":null,"explanation":null,"correct":null,"correctRate":null}]}"""
        val submission = json.decodeFromString(Submission.serializer(), body)
        assertEquals("IN_PROGRESS", submission.status)
        assertEquals("goes", submission.questions.single().option("B"))
        assertNull(submission.questions.single().correctOption)
    }

    @Test
    fun readsAPracticeResultWithPointsAndStreak() {
        val body = """{"sessionId":2,"mode":"RANDOM","topicId":null,"topicName":null,"status":"SUBMITTED","questionCount":3,"correctCount":2,"score":6.67,
            "pointsEarned":12,"startedAt":"2026-10-01T08:30:36.070857Z","submittedAt":"2026-10-01T08:30:36.139236Z","questions":[],"totalPoints":12,
            "streak":{"currentStreak":1,"longestStreak":1,"lastActiveDate":"2026-10-01","activeToday":true}}"""
        val round = json.decodeFromString(PracticeRound.serializer(), body)
        assertEquals(6.67, round.score!!, 0.0)
        assertEquals(12, round.totalPoints)
        assertEquals(1, round.streak!!.currentStreak)
    }

    @Test
    fun readsTheWeeklyRanking() {
        val body = """{"weekStart":"2026-09-28","weekEnd":"2026-10-04","entries":[{"rank":1,"studentId":2,"fullName":"Nguyễn Văn A","points":32}],
            "me":{"rank":1,"weekPoints":32,"totalPoints":32,"recent":[{"points":21,"reason":"EXERCISE","detail":"Bài 3: Luyện thêm","createdAt":"2026-10-01T08:38:00Z"}]}}"""
        val ranking = json.decodeFromString(WeeklyRanking.serializer(), body)
        assertEquals("Nguyễn Văn A", ranking.entries.single().fullName)
        assertEquals("EXERCISE", ranking.me!!.recent.single().reason)
    }

    @Test
    fun readsTheVocabularyNotebook() {
        val body = """[{"id":1,"word":"persevere","meaning":"kiên trì","example":"Persevere and you will succeed.",
            "createdAt":"2026-10-01T08:38:52.568305Z","updatedAt":"2026-10-01T08:38:52.568305Z"}]"""
        val words = json.decodeFromString(kotlinx.serialization.builtins.ListSerializer(Vocabulary.serializer()), body)
        assertEquals("kiên trì", words.single().meaning)
        val noExample = json.encodeToString(VocabularyRequest.serializer(), VocabularyRequest("diligent", "chăm chỉ"))
        assertEquals("""{"word":"diligent","meaning":"chăm chỉ"}""", noExample)
    }

    @Test
    fun readsTheNotificationInbox() {
        val body = """{"unread":1,"items":[
            {"id":8,"kind":"EXERCISE_DUE_SOON","title":"Sắp hết hạn: Bài 3","body":"Hạn nộp 10:00 04/10/2026, còn khoảng 7 giờ. Bạn chưa nộp bài này.","link":"/exercises/3","createdAt":"2026-10-04T02:51:00Z","read":false},
            {"id":5,"kind":"EXERCISE_ASSIGNED","title":"Bài tập mới: Bài 3","body":"Lớp Tiếng Anh 10A1. Hạn nộp 10:00 04/10/2026.","link":null,"createdAt":"2026-10-01T03:00:00.123456Z","read":true}]}"""
        val inbox = json.decodeFromString(Inbox.serializer(), body)
        assertEquals(1, inbox.unread)
        assertEquals("/exercises/3", inbox.items.first().link)
        assertNull(inbox.items.last().link)
    }

    @Test
    fun readingANotificationLowersTheUnreadCountOnce() {
        val inbox = Inbox(
            2,
            listOf(
                AppNotification(2, "EXERCISE_DUE_SOON", "Sắp hết hạn", "b", "/exercises/3", "2026-10-04T02:51:00Z", read = false),
                AppNotification(1, "EXERCISE_ASSIGNED", "Bài tập mới", "b", "/exercises/3", "2026-10-01T03:00:00Z", read = false),
            ),
        )
        val once = inbox.markRead(2)
        assertEquals(1, once.unread)
        assertEquals(once, once.markRead(2))
        assertEquals(inbox, inbox.markRead(99))
        val all = inbox.markAllRead()
        assertEquals(0, all.unread)
        assertFalse(all.items.any { !it.read })
    }

    @Test
    fun aRandomPracticeRoundIsSentWithoutTopic() {
        val text = json.encodeToString(PracticeStartRequest.serializer(), PracticeStartRequest("RANDOM", null, 10))
        assertEquals("""{"mode":"RANDOM","questionCount":10}""", text)
        assertFalse(text.contains("topicId"))
    }
}
