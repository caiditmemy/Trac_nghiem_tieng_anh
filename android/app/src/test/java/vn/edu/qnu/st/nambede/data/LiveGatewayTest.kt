package vn.edu.qnu.st.nambede.data

import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test

/**
 * Calls the real API Gateway with the app's own client, to check the models match what the services send.
 * Runs only when NAMBEDE_API_URL is set, e.g. NAMBEDE_API_URL=http://gateway:8000/api/ on the compose network.
 */
class LiveGatewayTest {

    private val baseUrl = System.getenv("NAMBEDE_API_URL")

    private class MemorySession : Session {
        override var token: String? = null
        override fun clear() {
            token = null
        }
    }

    @Test
    fun aStudentUsesTheSameGatewayAsTheWebApp() = runTest {
        assumeTrue("NAMBEDE_API_URL is not set", baseUrl != null)
        val session = MemorySession()
        val client = ApiClient(baseUrl!!, session)

        val login = client.call { login(LoginRequest("student1@nambede.local", "Student@123")) }
        assertEquals("STUDENT", login.user.role)
        session.token = login.accessToken

        val dashboard = client.call { dashboard() }
        assertEquals(login.user.fullName, dashboard.student.name)
        val classes = client.call { classes() }
        val exercises = client.call { exercises() }
        val limit = client.call { practiceLimit() }
        val topics = client.call { topics() }
        val rounds = client.call { practiceRounds() }
        val ranking = client.call { ranking(10) }
        val words = client.call { vocabularies() }
        val inbox = client.call { notifications(20) }

        assertTrue(limit.maxQuestions == 20 || limit.maxQuestions == 50)
        assertTrue(ranking.me != null)
        assertTrue(inbox.unread >= inbox.items.count { !it.read })
        println(
            "Live gateway: ${dashboard.student.name}, ${classes.size} classes, ${exercises.size} exercises, " +
                "${topics.size} topics, ${rounds.size} practice rounds, ${words.size} saved words, ${limit.accountType} ${limit.maxQuestions} questions, " +
                "${dashboard.points} points, rank ${dashboard.weeklyRank}, ${inbox.unread} unread notifications",
        )
    }
}
