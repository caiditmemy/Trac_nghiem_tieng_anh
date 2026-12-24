package vn.edu.qnu.st.nambede.data

import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path
import retrofit2.http.Query

/** Every call goes to the API Gateway, exactly like the web app; the gateway forwards to the services. */
interface NamBeDeApi {
    @POST("auth/login")
    suspend fun login(@Body body: LoginRequest): LoginResponse

    @GET("users/me")
    suspend fun me(): User

    @PUT("users/me")
    suspend fun updateMe(@Body body: UpdateNameRequest): User

    /** 204 on success; a wrong current password answers 403 (not 401), so the session is kept. */
    @PUT("users/me/password")
    suspend fun changePassword(@Body body: ChangePasswordRequest)

    @GET("dashboard/student")
    suspend fun dashboard(): StudentDashboard

    @GET("classes")
    suspend fun classes(): List<ClassInfo>

    @POST("classes/join")
    suspend fun joinClass(@Body body: JoinClassRequest): ClassInfo

    @GET("exercises")
    suspend fun exercises(): List<ExerciseSummary>

    @POST("exercises/{id}/start")
    suspend fun startExercise(@Path("id") exerciseId: Long): Submission

    @POST("submissions/{id}/answer")
    suspend fun answer(@Path("id") submissionId: Long, @Body body: AnswerRequest): Submission

    @POST("submissions/{id}/submit")
    suspend fun submit(@Path("id") submissionId: Long): Submission

    @GET("topics")
    suspend fun topics(): List<Topic>

    @GET("practice/limit")
    suspend fun practiceLimit(): PracticeLimit

    @GET("practice/sessions")
    suspend fun practiceRounds(): List<PracticeRound>

    @GET("practice/sessions/{id}")
    suspend fun practiceRound(@Path("id") sessionId: Long): PracticeRound

    @POST("practice/start")
    suspend fun startPractice(@Body body: PracticeStartRequest): PracticeRound

    @POST("practice/submit")
    suspend fun submitPractice(@Body body: PracticeSubmitRequest): PracticeRound

    @GET("ranking/weekly")
    suspend fun ranking(@Query("limit") limit: Int = 10): WeeklyRanking

    @GET("vocabularies")
    suspend fun vocabularies(): List<Vocabulary>

    @POST("vocabularies")
    suspend fun addWord(@Body body: VocabularyRequest): Vocabulary

    @PUT("vocabularies/{id}")
    suspend fun updateWord(@Path("id") id: Long, @Body body: VocabularyRequest): Vocabulary

    @DELETE("vocabularies/{id}")
    suspend fun deleteWord(@Path("id") id: Long)

    /** Notification Service: new exercises and due dates coming up, newest first. */
    @GET("notifications")
    suspend fun notifications(@Query("limit") limit: Int = 20): Inbox

    /** 204; another user's notification answers 404. */
    @POST("notifications/{id}/read")
    suspend fun readNotification(@Path("id") id: Long)

    /** 204 */
    @POST("notifications/read-all")
    suspend fun readAllNotifications()
}
