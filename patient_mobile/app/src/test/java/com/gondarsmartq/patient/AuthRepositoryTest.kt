package com.gondarsmartq.patient

import com.gondarsmartq.patient.core.common.AppError
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.database.CachedFacilityEntity
import com.gondarsmartq.patient.core.database.CachedQueueSnapshotEntity
import com.gondarsmartq.patient.core.database.FacilityCacheDao
import com.gondarsmartq.patient.core.database.QueueSnapshotDao
import com.gondarsmartq.patient.core.datastore.TokenStorage
import com.gondarsmartq.patient.core.network.AuthApiService
import com.gondarsmartq.patient.core.network.AuthInterceptor
import com.gondarsmartq.patient.core.network.RefreshSessionCoordinator
import com.gondarsmartq.patient.core.network.SessionStateManager
import com.gondarsmartq.patient.core.network.TokenAuthenticator
import com.gondarsmartq.patient.core.network.TokenRefreshApiService
import com.gondarsmartq.patient.data.models.UserRole
import com.gondarsmartq.patient.data.remote.RemoteAuthDataSource
import com.gondarsmartq.patient.data.repositories.AuthRepositoryImpl
import com.gondarsmartq.patient.domain.models.AuthSessionState
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

private class FakeFacilityDao : FacilityCacheDao {
    var clearedCount = 0
    override fun observeActiveFacilities(): Flow<List<CachedFacilityEntity>> = MutableStateFlow(emptyList())
    override suspend fun getActiveFacilities(): List<CachedFacilityEntity> = emptyList()
    override suspend fun getFacilityById(facilityId: String): CachedFacilityEntity? = null
    override suspend fun getFacilitiesByIds(ids: List<String>): List<CachedFacilityEntity> = emptyList()
    override suspend fun upsertAll(items: List<CachedFacilityEntity>) {}
    override suspend fun clearAll() {
        clearedCount++
    }
}

private class FakeQueueDao : QueueSnapshotDao {
    var clearedCount = 0
    override fun observeSnapshots(): Flow<List<CachedQueueSnapshotEntity>> = MutableStateFlow(emptyList())
    override suspend fun upsertAll(items: List<CachedQueueSnapshotEntity>) {}
    override suspend fun clearAll() {
        clearedCount++
    }
}

private class RepoTokenStorage : TokenStorage {
    private var access: String? = null
    private var refresh: String? = null
    private val flow = MutableStateFlow(false)

    override suspend fun saveTokens(accessToken: String, refreshToken: String) =
        saveTokensSync(accessToken, refreshToken)
    override fun saveTokensSync(accessToken: String, refreshToken: String) {
        access = accessToken; refresh = refreshToken; flow.value = true
    }
    override suspend fun getAccessToken(): String? = access
    override suspend fun getRefreshToken(): String? = refresh
    override fun currentAccessTokenSync(): String? = access
    override fun currentRefreshTokenSync(): String? = refresh
    override fun hasStoredSessionFlow(): Flow<Boolean> = flow
    override suspend fun clearTokens() = clearTokensSync()
    override fun clearTokensSync() {
        access = null; refresh = null; flow.value = false
    }
}

class AuthRepositoryTest {

    private lateinit var server: MockWebServer
    private lateinit var tokenStorage: RepoTokenStorage
    private lateinit var sessionStateManager: SessionStateManager
    private lateinit var facilityDao: FakeFacilityDao
    private lateinit var queueDao: FakeQueueDao
    private lateinit var repository: AuthRepositoryImpl

    private val json = Json { ignoreUnknownKeys = true; explicitNulls = false }

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        tokenStorage = RepoTokenStorage()
        sessionStateManager = SessionStateManager()
        facilityDao = FakeFacilityDao()
        queueDao = FakeQueueDao()

        val refreshRetrofit = Retrofit.Builder()
            .baseUrl(server.url("/"))
            .client(OkHttpClient.Builder().build())
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
        val refreshApi = refreshRetrofit.create(TokenRefreshApiService::class.java)
        val coordinator = RefreshSessionCoordinator(tokenStorage, refreshApi, sessionStateManager)

        val mainClient = OkHttpClient.Builder()
            .addInterceptor(AuthInterceptor(tokenStorage))
            .authenticator(TokenAuthenticator(coordinator))
            .build()
        val authApi = Retrofit.Builder()
            .baseUrl(server.url("/"))
            .client(mainClient)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(AuthApiService::class.java)

        repository = AuthRepositoryImpl(
            remoteAuthDataSource = RemoteAuthDataSource(authApi),
            tokenStorage = tokenStorage,
            refreshCoordinator = coordinator,
            sessionStateManager = sessionStateManager,
            facilityCacheDao = facilityDao,
            queueSnapshotDao = queueDao,
        )
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    private fun userJson(role: String = "PATIENT", active: Boolean = true): String = """
        {
          "id": "11111111-1111-1111-1111-111111111111",
          "full_name": "Abebe Bikila",
          "phone_number": "+251911223344",
          "email": "abebe@example.com",
          "role": "$role",
          "is_active": $active,
          "created_at": "2026-11-30T08:00:00Z"
        }
    """.trimIndent()

    private fun loginPairJson(role: String = "PATIENT"): String = """
        {
          "access_token": "acc.jwt.1",
          "refresh_token": "ref.jwt.1",
          "token_type": "bearer",
          "expires_in": 900,
          "user": ${userJson(role = role)}
        }
    """.trimIndent()

    @Test
    fun `register maps normalized Ethiopian phone without role field and handles 201 and 409`() = runTest {
        server.enqueue(MockResponse().setResponseCode(201).setBody(userJson()))

        val res = repository.register(
            fullName = "Abebe   Bikila",
            phoneNumber = "0911223344",
            email = " ABEBE@EXAMPLE.COM ",
            password = "Password123",
            passwordConfirm = "Password123",
        )
        assertTrue(res is AppResult.Success)
        assertEquals(UserRole.PATIENT, (res as AppResult.Success).data.role)

        val recorded = server.takeRequest()
        val body = recorded.body.readUtf8()
        assertTrue(body.contains("\"full_name\":\"Abebe Bikila\""))
        assertTrue(body.contains("\"phone_number\":\"+251911223344\""))
        assertTrue(body.contains("\"email\":\"abebe@example.com\""))
        assertFalse(body.contains("\"role\""))
        assertNull(tokenStorage.currentAccessTokenSync())

        server.enqueue(
            MockResponse().setResponseCode(409)
                .setBody("""{"detail":"An account with this phone number already exists."}"""),
        )
        val dupRes = repository.register("Abebe", "0911223344", null, "Password123", "Password123")
        assertTrue(dupRes is AppResult.Error)
        assertEquals(409, ((dupRes as AppResult.Error).error as AppError.HttpError).statusCode)
    }

    @Test
    fun `login succeeds for PATIENT, handles 401 and 429, and rejects STAFF or ADMIN roles`() = runTest {
        server.enqueue(MockResponse().setResponseCode(200).setBody(loginPairJson("PATIENT")))
        val ok = repository.login("0911223344", "Password123")
        assertTrue(ok is AppResult.Success)
        assertEquals("acc.jwt.1", tokenStorage.currentAccessTokenSync())
        assertTrue(repository.sessionState.value is AuthSessionState.Authenticated)

        server.enqueue(MockResponse().setResponseCode(401).setBody("""{"detail":"Invalid credentials."}"""))
        val bad = repository.login("0911223344", "WrongPass1")
        assertTrue(bad is AppResult.Error)
        assertEquals("Invalid credentials.", (bad as AppResult.Error).error.userMessage)

        server.enqueue(MockResponse().setResponseCode(429).setBody("""{"detail":"Too many login attempts."}"""))
        val rateLimited = repository.login("0911223344", "WrongPass1")
        assertEquals(429, ((rateLimited as AppResult.Error).error as AppError.HttpError).statusCode)

        // STAFF login must be rejected, logged out remotely, and tokens wiped
        server.enqueue(MockResponse().setResponseCode(200).setBody(loginPairJson("STAFF")))
        server.enqueue(MockResponse().setResponseCode(200).setBody("""{"detail":"Successfully logged out."}"""))
        val staffDenied = repository.login("+251911000001", "StaffPass123")
        assertTrue(staffDenied is AppResult.Error)
        assertEquals(403, ((staffDenied as AppResult.Error).error as AppError.HttpError).statusCode)
        assertNull(tokenStorage.currentAccessTokenSync())
        assertTrue(repository.sessionState.value is AuthSessionState.Unauthenticated)
    }

    @Test
    fun `restoreSession restores PATIENT, rejects ADMIN, and preserves tokens when backend unreachable`() = runTest {
        // No tokens -> Unauthenticated without HTTP call
        assertTrue(repository.restoreSession() is AuthSessionState.Unauthenticated)
        assertEquals(0, server.requestCount)

        // Valid stored tokens + PATIENT -> Authenticated
        tokenStorage.saveTokens("acc.ok", "ref.ok")
        server.enqueue(MockResponse().setResponseCode(200).setBody(userJson("PATIENT")))
        val restored = repository.restoreSession()
        assertTrue(restored is AuthSessionState.Authenticated)

        // Stored tokens + ADMIN returned by /auth/me -> revokes and clears tokens
        server.enqueue(MockResponse().setResponseCode(200).setBody(userJson("ADMIN")))
        server.enqueue(MockResponse().setResponseCode(200).setBody("""{"detail":"Successfully logged out."}"""))
        val adminRejected = repository.restoreSession()
        assertTrue(adminRejected is AuthSessionState.Unauthenticated)
        assertNull(tokenStorage.currentAccessTokenSync())

        // Backend unavailable (503) -> ServerUnavailable AND encrypted tokens stay intact
        tokenStorage.saveTokens("acc.keep", "ref.keep")
        server.enqueue(MockResponse().setResponseCode(503).setBody("""{"detail":"Service unavailable"}"""))
        val unavailable = repository.restoreSession()
        assertTrue(unavailable is AuthSessionState.ServerUnavailable)
        assertEquals("acc.keep", tokenStorage.currentAccessTokenSync())
        assertEquals("ref.keep", tokenStorage.currentRefreshTokenSync())
    }

    @Test
    fun `logout revokes server session, clears local tokens and Room caches, and handles offline fallback`() = runTest {
        tokenStorage.saveTokens("acc.1", "ref.1")
        server.enqueue(MockResponse().setResponseCode(200).setBody("""{"detail":"Successfully logged out."}"""))

        val res = repository.logout()
        assertTrue(res.serverSessionRevoked)
        assertNull(tokenStorage.currentAccessTokenSync())
        assertNull(tokenStorage.currentRefreshTokenSync())
        assertEquals(1, facilityDao.clearedCount)
        assertEquals(1, queueDao.clearedCount)
        assertTrue(repository.sessionState.value is AuthSessionState.Unauthenticated)

        val req = server.takeRequest()
        assertEquals("/api/v1/auth/logout", req.path)
        assertTrue(req.body.readUtf8().contains("ref.1"))

        // Offline logout still clears local session safely
        tokenStorage.saveTokens("acc.2", "ref.2")
        server.enqueue(MockResponse().setResponseCode(500).setBody("""{"detail":"Server error"}"""))
        val offlineRes = repository.logout()
        assertFalse(offlineRes.serverSessionRevoked)
        assertNull(tokenStorage.currentAccessTokenSync())
        assertTrue(repository.sessionState.value is AuthSessionState.Unauthenticated)
    }
}
