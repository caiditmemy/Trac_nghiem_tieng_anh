package vn.edu.qnu.st.nambede.data

import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test

class ApiClientTest {

    private class FakeSession(override var token: String?) : Session {
        override fun clear() {
            token = null
        }
    }

    private val server = MockWebServer()
    private lateinit var session: FakeSession
    private lateinit var client: ApiClient

    @Before
    fun start() {
        server.start()
        session = FakeSession("jwt-token")
        client = ApiClient(server.url("/api/").toString(), session)
    }

    @After
    fun stop() {
        server.shutdown()
    }

    private suspend fun failure(block: suspend () -> Unit): ApiException {
        try {
            block()
        } catch (error: ApiException) {
            return error
        }
        fail("expected an ApiException")
        throw AssertionError()
    }

    @Test
    fun sendsTheTokenToTheGateway() = runTest {
        server.enqueue(MockResponse().setBody("""{"weekStart":"2026-09-28","weekEnd":"2026-10-04","entries":[],"me":null}"""))
        client.call { ranking(0) }
        val request = server.takeRequest()
        assertEquals("/api/ranking/weekly?limit=0", request.path)
        assertEquals("Bearer jwt-token", request.getHeader("Authorization"))
    }

    @Test
    fun errorsCarryTheStatusAndTheServersMessage() = runTest {
        server.enqueue(MockResponse().setResponseCode(403).setBody("""{"status":403,"error":"Forbidden","message":"FREE accounts can practise at most 20 questions per round","path":"/practice/start"}"""))
        val error = failure { client.call { startPractice(PracticeStartRequest("RANDOM", null, 30)) } }
        assertEquals(403, error.status)
        assertEquals("FREE accounts can practise at most 20 questions per round", error.message)
        assertEquals("Tài khoản FREE", errorText(error, mapOf(403 to "Tài khoản FREE")))
    }

    @Test
    fun anExpiredTokenSignsTheUserOut() = runTest {
        server.enqueue(MockResponse().setResponseCode(401).setBody("""{"status":401,"message":"Invalid or expired token"}"""))
        val error = failure { client.call { me() } }
        assertEquals(401, error.status)
        assertNull(session.token)
    }

    @Test
    fun deletingAWordSucceedsWithAnEmptyAnswer() = runTest {
        server.enqueue(MockResponse().setResponseCode(204))
        client.call { deleteWord(7) }
        val request = server.takeRequest()
        assertEquals("DELETE", request.method)
        assertEquals("/api/vocabularies/7", request.path)
    }

    @Test
    fun aWrongCurrentPasswordKeepsTheSession() = runTest {
        server.enqueue(MockResponse().setResponseCode(403).setBody("""{"status":403,"message":"Current password is incorrect"}"""))
        val error = failure { client.call { changePassword(ChangePasswordRequest("sai", "Moi@2026")) } }
        assertEquals(403, error.status)
        assertEquals("jwt-token", session.token)
    }

    @Test
    fun tooManyWrongPasswordsAsksToWait() = runTest {
        server.enqueue(MockResponse().setResponseCode(429).setHeader("Retry-After", "240").setBody("""{"status":429,"message":"Too many failed sign-ins, try again in 240 seconds"}"""))
        val error = failure { client.call { login(LoginRequest("student1@nambede.local", "sai")) } }
        assertEquals(429, error.status)
        assertEquals("Bạn đã nhập sai quá nhiều lần. Vui lòng thử lại sau ít phút.", errorText(error))
    }

    @Test
    fun notificationsGoThroughTheGateway() = runTest {
        server.enqueue(MockResponse().setBody("""{"unread":0,"items":[]}"""))
        server.enqueue(MockResponse().setResponseCode(204))
        server.enqueue(MockResponse().setResponseCode(204))
        assertEquals(0, client.call { notifications(30) }.unread)
        client.call { readNotification(8) }
        client.call { readAllNotifications() }
        assertEquals("/api/notifications?limit=30", server.takeRequest().path)
        val read = server.takeRequest()
        assertEquals("POST", read.method)
        assertEquals("/api/notifications/8/read", read.path)
        assertEquals("/api/notifications/read-all", server.takeRequest().path)
    }

    @Test
    fun noConnectionBecomesStatusZero() = runTest {
        server.shutdown()
        val error = failure { client.call { me() } }
        assertEquals(0, error.status)
        assertEquals("Không kết nối được máy chủ. Kiểm tra mạng và địa chỉ gateway.", errorText(error))
    }
}
