package com.gondarsmartq.patient

import com.gondarsmartq.patient.core.datastore.TokenStorage
import com.gondarsmartq.patient.core.network.AuthInterceptor
import com.gondarsmartq.patient.core.network.RefreshSessionCoordinator
import com.gondarsmartq.patient.core.network.SessionStateManager
import com.gondarsmartq.patient.core.network.TokenAuthenticator
import com.gondarsmartq.patient.core.network.TokenRefreshApiService
import com.gondarsmartq.patient.domain.models.AuthSessionState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.atomic.AtomicInteger

private class MutableInMemoryTokenStorage(
    initialAccess: String?,
    initialRefresh: String?,
) : TokenStorage {
    private val lock = Any()
    private var access: String? = initialAccess
    private var refresh: String? = initialRefresh
    private val flow = MutableStateFlow(initialAccess != null || initialRefresh != null)

    override suspend fun saveTokens(accessToken: String, refreshToken: String) =
        saveTokensSync(accessToken, refreshToken)

    override fun saveTokensSync(accessToken: String, refreshToken: String) {
        synchronized(lock) {
            access = accessToken
            refresh = refreshToken
            flow.value = true
        }
    }

    override suspend fun getAccessToken(): String? = currentAccessTokenSync()
    override suspend fun getRefreshToken(): String? = currentRefreshTokenSync()
    override fun currentAccessTokenSync(): String? = synchronized(lock) { access }
    override fun currentRefreshTokenSync(): String? = synchronized(lock) { refresh }
    override fun hasStoredSessionFlow(): Flow<Boolean> = flow
    override suspend fun clearTokens() = clearTokensSync()

    override fun clearTokensSync() {
        synchronized(lock) {
            access = null
            refresh = null
            flow.value = false
        }
    }
}

class RefreshRotationAndAuthenticatorTest {

    private lateinit var server: MockWebServer
    private val json = Json { ignoreUnknownKeys = true }

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    private fun buildClientPair(
        tokenStorage: TokenStorage,
        sessionStateManager: SessionStateManager,
    ): OkHttpClient {
        val refreshClient = OkHttpClient.Builder().build()
        val refreshApi = Retrofit.Builder()
            .baseUrl(server.url("/"))
            .client(refreshClient)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(TokenRefreshApiService::class.java)

        val coordinator = RefreshSessionCoordinator(
            tokenStorage = tokenStorage,
            refreshApiService = refreshApi,
            sessionStateManager = sessionStateManager,
        )
        return OkHttpClient.Builder()
            .addInterceptor(AuthInterceptor(tokenStorage))
            .authenticator(TokenAuthenticator(coordinator))
            .build()
    }

    private fun refreshSuccessBody(access: String, refresh: String, role: String = "PATIENT"): String =
        """
        {
          "access_token": "$access",
          "refresh_token": "$refresh",
          "token_type": "bearer",
          "expires_in": 900,
          "user": {
            "id": "11111111-1111-1111-1111-111111111111",
            "full_name": "Tigist Tadesse",
            "phone_number": "+251911223344",
            "email": "tigist@example.com",
            "role": "$role",
            "is_active": true,
            "created_at": "2026-11-30T08:00:00Z"
          }
        }
        """.trimIndent()

    @Test
    fun `single 401 rotates both tokens atomically and retries protected call`() = runTest {
        val storage = MutableInMemoryTokenStorage("access-old", "refresh-old")
        val sessionStateManager = SessionStateManager()
        val client = buildClientPair(storage, sessionStateManager)

        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                return when (request.path) {
                    "/api/v1/auth/me" -> {
                        if (request.getHeader("Authorization") == "Bearer access-new") {
                            MockResponse().setResponseCode(200).setBody("""{"ok":true}""")
                        } else {
                            MockResponse().setResponseCode(401).setBody("""{"detail":"Expired"}""")
                        }
                    }
                    "/api/v1/auth/refresh" -> {
                        assertTrue(request.body.readUtf8().contains("refresh-old"))
                        assertNull(request.getHeader("Authorization"))
                        MockResponse().setResponseCode(200)
                            .setBody(refreshSuccessBody("access-new", "refresh-new"))
                    }
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val resp = client.newCall(
            Request.Builder().url(server.url("/api/v1/auth/me")).build(),
        ).execute()

        assertEquals(200, resp.code)
        assertEquals("access-new", storage.currentAccessTokenSync())
        assertEquals("refresh-new", storage.currentRefreshTokenSync())
        assertTrue(sessionStateManager.sessionState.value is AuthSessionState.Authenticated)
    }

    @Test
    fun `concurrent 401 responses trigger exactly one refresh rotation call`() = runTest {
        val storage = MutableInMemoryTokenStorage("access-v1", "refresh-v1")
        val sessionStateManager = SessionStateManager()
        val client = buildClientPair(storage, sessionStateManager)
        val refreshCount = AtomicInteger(0)

        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                return when (request.path) {
                    "/api/v1/auth/refresh" -> {
                        refreshCount.incrementAndGet()
                        Thread.sleep(60)
                        MockResponse().setResponseCode(200)
                            .setBody(refreshSuccessBody("access-v2", "refresh-v2"))
                    }
                    "/api/v1/appointments/my" -> {
                        if (request.getHeader("Authorization") == "Bearer access-v2") {
                            MockResponse().setResponseCode(200).setBody("""{"items":[],"total":0}""")
                        } else {
                            MockResponse().setResponseCode(401).setBody("""{"detail":"Expired"}""")
                        }
                    }
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val results = (1..4).map {
            async(Dispatchers.IO) {
                client.newCall(
                    Request.Builder().url(server.url("/api/v1/appointments/my")).build(),
                ).execute().use { it.code }
            }
        }.awaitAll()

        assertEquals(listOf(200, 200, 200, 200), results)
        assertEquals(1, refreshCount.get())
        assertEquals("access-v2", storage.currentAccessTokenSync())
        assertEquals("refresh-v2", storage.currentRefreshTokenSync())
    }

    @Test
    fun `failed refresh clears local session and prevents retry loops`() = runTest {
        val storage = MutableInMemoryTokenStorage("access-old", "refresh-revoked")
        val sessionStateManager = SessionStateManager()
        val client = buildClientPair(storage, sessionStateManager)
        val refreshCalls = AtomicInteger(0)

        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                return when (request.path) {
                    "/api/v1/auth/refresh" -> {
                        refreshCalls.incrementAndGet()
                        MockResponse().setResponseCode(401)
                            .setBody("""{"detail":"Refresh token has been revoked."}""")
                    }
                    "/api/v1/auth/me" -> MockResponse().setResponseCode(401)
                        .setBody("""{"detail":"Unauthorized"}""")
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val resp = client.newCall(
            Request.Builder().url(server.url("/api/v1/auth/me")).build(),
        ).execute()

        assertEquals(401, resp.code)
        assertEquals(1, refreshCalls.get())
        assertNull(storage.currentAccessTokenSync())
        assertNull(storage.currentRefreshTokenSync())
        val finalSession = sessionStateManager.sessionState.value
        assertTrue(finalSession is AuthSessionState.Unauthenticated)
        assertEquals(
            "Refresh token has been revoked.",
            (finalSession as AuthSessionState.Unauthenticated).noticeMessage,
        )
    }
}
