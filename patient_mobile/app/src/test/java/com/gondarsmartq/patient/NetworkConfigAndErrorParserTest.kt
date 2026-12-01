package com.gondarsmartq.patient

import com.gondarsmartq.patient.core.datastore.TokenStorage
import com.gondarsmartq.patient.core.network.ApiErrorParser
import com.gondarsmartq.patient.core.network.AuthInterceptor
import com.gondarsmartq.patient.core.network.HealthApiService
import com.gondarsmartq.patient.core.network.NetworkConfig
import com.gondarsmartq.patient.core.network.safeApiCall
import com.gondarsmartq.patient.core.common.AppError
import com.gondarsmartq.patient.core.common.AppResult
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

private class FakeTokenStorage(
    initialAccessToken: String? = null,
) : TokenStorage {
    private var access: String? = initialAccessToken
    private var refresh: String? = null
    private val sessionFlow = MutableStateFlow(initialAccessToken != null)

    override suspend fun saveTokens(accessToken: String, refreshToken: String) =
        saveTokensSync(accessToken, refreshToken)

    override fun saveTokensSync(accessToken: String, refreshToken: String) {
        access = accessToken
        refresh = refreshToken
        sessionFlow.value = true
    }

    override suspend fun getAccessToken(): String? = access
    override suspend fun getRefreshToken(): String? = refresh
    override fun currentAccessTokenSync(): String? = access
    override fun currentRefreshTokenSync(): String? = refresh
    override fun hasStoredSessionFlow(): Flow<Boolean> = sessionFlow

    override suspend fun clearTokens() = clearTokensSync()

    override fun clearTokensSync() {
        access = null
        refresh = null
        sessionFlow.value = false
    }
}

class NetworkConfigAndErrorParserTest {

    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    @Test
    fun `normalizeBaseUrl appends trailing slash and validates schemes`() {
        assertEquals("http://10.0.2.2:8001/", NetworkConfig.normalizeBaseUrl("http://10.0.2.2:8001"))
        assertEquals("https://clinic.gondar.et/", NetworkConfig.normalizeBaseUrl("https://clinic.gondar.et/"))
        assertTrue(NetworkConfig.isHttpsUrl("https://clinic.gondar.et"))
        assertFalse(NetworkConfig.isHttpsUrl("http://10.0.2.2:8001"))
        assertFalse(NetworkConfig.isValidBaseUrl("ftp://10.0.2.2:8001"))
        assertFalse(NetworkConfig.isValidBaseUrl("   "))
    }

    @Test
    fun `parseHttpError handles FastAPI string detail and 422 array errors`() {
        val err401 = ApiErrorParser.parseHttpError(401, """{"detail":"Invalid credentials."}""")
        assertEquals(401, err401.statusCode)
        assertEquals("Invalid credentials.", err401.userMessage)

        val err422 = ApiErrorParser.parseHttpError(
            422,
            """{"detail":[{"loc":["body","phone_number"],"msg":"Field required","type":"missing"}]}""",
        )
        assertEquals(422, err422.statusCode)
        assertEquals("phone_number: Field required", err422.userMessage)
        assertEquals(1, err422.fieldErrors.size)
    }

    @Test
    fun `AuthInterceptor attaches Bearer header on protected endpoints and skips public routes`() = runTest {
        val tokenStore = FakeTokenStorage(initialAccessToken = "test-jwt-value")
        val client = OkHttpClient.Builder()
            .addInterceptor(AuthInterceptor(tokenStore))
            .build()

        server.enqueue(MockResponse().setResponseCode(200).setBody("{}"))
        client.newCall(
            okhttp3.Request.Builder().url(server.url("/api/v1/appointments/my")).build(),
        ).execute().close()
        val protectedReq = server.takeRequest()
        assertEquals("Bearer test-jwt-value", protectedReq.getHeader("Authorization"))

        server.enqueue(MockResponse().setResponseCode(200).setBody("{}"))
        client.newCall(
            okhttp3.Request.Builder().url(server.url("/api/v1/auth/login")).build(),
        ).execute().close()
        val publicReq = server.takeRequest()
        assertNull(publicReq.getHeader("Authorization"))
    }

    @Test
    fun `HealthApiService parses Core Backend health response via MockWebServer`() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody("""{"status":"ok","service":"GondarSmartQ Core Backend API","version":"0.1.0","environment":"development","database":"connected"}"""),
        )
        val json = Json { ignoreUnknownKeys = true }
        val api = Retrofit.Builder()
            .baseUrl(server.url("/"))
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(HealthApiService::class.java)

        val result = safeApiCall { api.getHealth() }
        assertTrue(result is AppResult.Success)
        val data = (result as AppResult.Success).data
        assertEquals("ok", data.status)
        assertEquals("connected", data.database)

        server.enqueue(MockResponse().setResponseCode(503).setBody("""{"detail":"Database unavailable"}"""))
        val errResult = safeApiCall { api.getHealth() }
        assertTrue(errResult is AppResult.Error)
        val httpError = (errResult as AppResult.Error).error as AppError.HttpError
        assertEquals(503, httpError.statusCode)
        assertEquals("Database unavailable", httpError.userMessage)
    }
}
