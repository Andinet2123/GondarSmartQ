package com.gondarsmartq.patient

import com.gondarsmartq.patient.core.common.AppError
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.database.CachedDepartmentEntity
import com.gondarsmartq.patient.core.database.CachedFacilityEntity
import com.gondarsmartq.patient.core.database.CachedServiceEntity
import com.gondarsmartq.patient.core.database.DepartmentCacheDao
import com.gondarsmartq.patient.core.database.FacilityCacheDao
import com.gondarsmartq.patient.core.database.ServiceCacheDao
import com.gondarsmartq.patient.core.datastore.TokenStorage
import com.gondarsmartq.patient.core.network.AuthInterceptor
import com.gondarsmartq.patient.core.network.ClinicApiService
import com.gondarsmartq.patient.data.local.ClinicLocalDataSource
import com.gondarsmartq.patient.data.models.CacheFreshnessPolicy
import com.gondarsmartq.patient.data.models.DepartmentResponse
import com.gondarsmartq.patient.data.models.FacilityResponse
import com.gondarsmartq.patient.data.models.ServiceResponse
import com.gondarsmartq.patient.data.models.ServiceType
import com.gondarsmartq.patient.data.models.toDomain
import com.gondarsmartq.patient.data.remote.RemoteClinicDataSource
import com.gondarsmartq.patient.data.repositories.ClinicRepositoryImpl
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
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

private class InMemoryFacilityCacheDao : FacilityCacheDao {
    private val store = LinkedHashMap<String, CachedFacilityEntity>()
    private val flow = MutableStateFlow<List<CachedFacilityEntity>>(emptyList())

    override fun observeActiveFacilities(): Flow<List<CachedFacilityEntity>> = flow
    override suspend fun getActiveFacilities(): List<CachedFacilityEntity> =
        store.values.filter { it.isActive }.sortedBy { it.facilityName }
    override suspend fun getFacilityById(facilityId: String): CachedFacilityEntity? = store[facilityId]
    override suspend fun getFacilitiesByIds(ids: List<String>): List<CachedFacilityEntity> =
        ids.mapNotNull { store[it] }
    override suspend fun upsertAll(items: List<CachedFacilityEntity>) {
        items.forEach { store[it.id] = it }
        flow.value = getActiveFacilities()
    }
    override suspend fun clearAll() {
        store.clear()
        flow.value = emptyList()
    }
}

private class InMemoryDepartmentCacheDao : DepartmentCacheDao {
    private val store = LinkedHashMap<String, CachedDepartmentEntity>()

    override suspend fun getActiveDepartmentsByFacility(facilityId: String): List<CachedDepartmentEntity> =
        store.values.filter { it.facilityId == facilityId && it.isActive }.sortedBy { it.departmentName }
    override suspend fun getAllActiveDepartments(): List<CachedDepartmentEntity> =
        store.values.filter { it.isActive }.sortedBy { it.departmentName }
    override suspend fun getDepartmentById(departmentId: String): CachedDepartmentEntity? = store[departmentId]
    override suspend fun getDepartmentsByIds(ids: List<String>): List<CachedDepartmentEntity> =
        ids.mapNotNull { store[it] }
    override suspend fun upsertAll(items: List<CachedDepartmentEntity>) {
        items.forEach { store[it.id] = it }
    }
    override suspend fun clearAll() {
        store.clear()
    }
}

private class InMemoryServiceCacheDao(
    private val departmentDao: InMemoryDepartmentCacheDao,
) : ServiceCacheDao {
    private val store = LinkedHashMap<String, CachedServiceEntity>()

    override suspend fun getActiveServicesByDepartment(departmentId: String): List<CachedServiceEntity> =
        store.values.filter { it.departmentId == departmentId && it.isActive }.sortedBy { it.serviceName }

    override suspend fun getActiveServicesByFacility(facilityId: String): List<CachedServiceEntity> {
        val deptIds = departmentDao.getActiveDepartmentsByFacility(facilityId).map { it.id }.toSet()
        return store.values.filter { it.departmentId in deptIds && it.isActive }.sortedBy { it.serviceName }
    }

    override suspend fun getAllActiveServices(): List<CachedServiceEntity> =
        store.values.filter { it.isActive }.sortedBy { it.serviceName }
    override suspend fun getServiceById(serviceId: String): CachedServiceEntity? = store[serviceId]
    override suspend fun getServicesByIds(ids: List<String>): List<CachedServiceEntity> =
        ids.mapNotNull { store[it] }
    override suspend fun upsertAll(items: List<CachedServiceEntity>) {
        items.forEach { store[it.id] = it }
    }
    override suspend fun clearAll() {
        store.clear()
    }
}

private class CatalogTokenStorage(initialAccess: String?) : TokenStorage {
    private var access: String? = initialAccess
    private var refresh: String? = "refresh-token"
    private val flow = MutableStateFlow(initialAccess != null)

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

class ClinicRepositoryAndCacheTest {

    private lateinit var server: MockWebServer
    private lateinit var facilityDao: InMemoryFacilityCacheDao
    private lateinit var departmentDao: InMemoryDepartmentCacheDao
    private lateinit var serviceDao: InMemoryServiceCacheDao
    private lateinit var repository: ClinicRepositoryImpl

    private val json = Json { ignoreUnknownKeys = true; explicitNulls = false }

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        facilityDao = InMemoryFacilityCacheDao()
        departmentDao = InMemoryDepartmentCacheDao()
        serviceDao = InMemoryServiceCacheDao(departmentDao)

        val client = OkHttpClient.Builder()
            .addInterceptor(AuthInterceptor(CatalogTokenStorage("patient-jwt-123")))
            .build()
        val api = Retrofit.Builder()
            .baseUrl(server.url("/"))
            .client(client)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(ClinicApiService::class.java)

        repository = ClinicRepositoryImpl(
            remoteDataSource = RemoteClinicDataSource(api),
            localDataSource = ClinicLocalDataSource(facilityDao, departmentDao, serviceDao),
        )
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    private fun facilityJson(
        id: String = "fac-1",
        name: String = "Gondar Health Center",
        updatedAt: String = "2026-12-01T08:00:00Z",
    ): String = """
        {
          "id": "$id",
          "facility_name": "$name",
          "address": "Arada Subcity, Gondar",
          "contact_phone": "+251581112233",
          "is_active": true,
          "created_at": "2026-11-28T08:00:00Z",
          "updated_at": "$updatedAt"
        }
    """.trimIndent()

    private fun departmentJson(
        id: String = "dept-1",
        facilityId: String = "fac-1",
        name: String = "Outpatient Department",
    ): String = """
        {
          "id": "$id",
          "facility_id": "$facilityId",
          "department_name": "$name",
          "description": "Primary medical consultations",
          "is_active": true,
          "created_at": "2026-11-28T08:00:00Z",
          "updated_at": "2026-12-01T08:00:00Z"
        }
    """.trimIndent()

    private fun serviceJson(
        id: String = "svc-1",
        departmentId: String = "dept-1",
        name: String = "General Consultation",
        type: String = "GENERAL",
    ): String = """
        {
          "id": "$id",
          "department_id": "$departmentId",
          "service_name": "$name",
          "service_type": "$type",
          "average_consultation_minutes": 15.0,
          "is_active": true,
          "created_at": "2026-11-28T08:00:00Z",
          "updated_at": "2026-12-01T08:00:00Z"
        }
    """.trimIndent()

    @Test
    fun `getFacilities sends Bearer token, maps response, caches to Room, and handles empty lists`() = runTest {
        server.enqueue(
            MockResponse().setResponseCode(200)
                .setBody("""{"items":[${facilityJson()}],"total":1,"skip":0,"limit":20}"""),
        )

        val result = repository.getFacilities(skip = 0, limit = 20, search = "Gondar")
        assertTrue(result is AppResult.Success)
        val page = (result as AppResult.Success).data
        assertEquals(1, page.items.size)
        assertFalse(page.isFromCache)
        assertEquals("Gondar Health Center", page.items.first().facilityName)
        assertNotNull(facilityDao.getFacilityById("fac-1"))

        val req = server.takeRequest()
        assertEquals("Bearer patient-jwt-123", req.getHeader("Authorization"))
        assertTrue(req.path!!.contains("search=Gondar"))
        assertTrue(req.path!!.contains("is_active=true"))

        // Empty response
        server.enqueue(MockResponse().setResponseCode(200).setBody("""{"items":[],"total":0,"skip":0,"limit":20}"""))
        val emptyRes = repository.getFacilities(skip = 0, limit = 20, search = "NoSuchClinic")
        assertTrue(emptyRes is AppResult.Success)
        assertEquals(0, (emptyRes as AppResult.Success).data.items.size)
    }

    @Test
    fun `getFacilities propagates 401 auth errors even when cache exists and falls back cleanly on 503`() = runTest {
        server.enqueue(
            MockResponse().setResponseCode(200)
                .setBody("""{"items":[${facilityJson(id = "fac-1", name = "Azezo Clinic")},${facilityJson(id = "fac-2", name = "Maraki Clinic")}],"total":2,"skip":0,"limit":20}"""),
        )
        assertTrue(repository.getFacilities() is AppResult.Success)

        // 401 MUST NOT be hidden behind offline cache
        server.enqueue(MockResponse().setResponseCode(401).setBody("""{"detail":"Invalid token"}"""))
        val authFail = repository.getFacilities()
        assertTrue(authFail is AppResult.Error)
        assertEquals(401, ((authFail as AppResult.Error).error as AppError.HttpError).statusCode)

        // 503 backend unavailable falls back to filtered Room cache cleanly
        server.enqueue(MockResponse().setResponseCode(503).setBody("""{"detail":"Unavailable"}"""))
        val cachedRes = repository.getFacilities(search = "Maraki")
        assertTrue(cachedRes is AppResult.Success)
        val cachedPage = (cachedRes as AppResult.Success).data
        assertTrue(cachedPage.isFromCache)
        assertEquals(1, cachedPage.items.size)
        assertEquals("Maraki Clinic", cachedPage.items.first().facilityName)
    }

    @Test
    fun `cache freshness rejects stale facility updates and accepts newer updates`() = runTest {
        assertFalse(
            CacheFreshnessPolicy.shouldReplace(
                existingUpdatedAt = "2026-12-01T10:00:00Z",
                incomingUpdatedAt = "2026-12-01T09:00:00Z",
            ),
        )
        assertTrue(
            CacheFreshnessPolicy.shouldReplace(
                existingUpdatedAt = "2026-12-01T10:00:00Z",
                incomingUpdatedAt = "2026-12-01T11:00:00Z",
            ),
        )

        val local = ClinicLocalDataSource(facilityDao, departmentDao, serviceDao)
        local.saveFacilities(
            listOf(
                FacilityResponse("f1", "Newer Name", "Addr", "+251911000000", true, "2026-12-01T08:00:00Z", "2026-12-01T10:00:00Z").toDomain(),
            ),
        )
        // Attempt stale overwrite
        local.saveFacilities(
            listOf(
                FacilityResponse("f1", "Stale Name", "Addr", "+251911000000", true, "2026-12-01T08:00:00Z", "2026-12-01T09:00:00Z").toDomain(),
            ),
        )
        assertEquals("Newer Name", facilityDao.getFacilityById("f1")?.facilityName)

        // Valid newer overwrite
        local.saveFacilities(
            listOf(
                FacilityResponse("f1", "Updated Name", "Addr", "+251911000000", true, "2026-12-01T08:00:00Z", "2026-12-01T12:00:00Z").toDomain(),
            ),
        )
        assertEquals("Updated Name", facilityDao.getFacilityById("f1")?.facilityName)
    }

    @Test
    fun `departments and services retrieval, DTO mapping, and offline filtering work cleanly`() = runTest {
        server.enqueue(
            MockResponse().setResponseCode(200)
                .setBody("""{"items":[${departmentJson()}],"total":1,"skip":0,"limit":50}"""),
        )
        val deptRes = repository.getDepartments(facilityId = "fac-1")
        assertTrue(deptRes is AppResult.Success)
        assertEquals("Outpatient Department", (deptRes as AppResult.Success).data.items.first().departmentName)

        server.enqueue(
            MockResponse().setResponseCode(200)
                .setBody("""{"items":[${serviceJson(id = "svc-1", name = "General Consult", type = "GENERAL")},${serviceJson(id = "svc-2", name = "Triage Emergency", type = "EMERGENCY")}],"total":2,"skip":0,"limit":50}"""),
        )
        val svcRes = repository.getServices(facilityId = "fac-1")
        assertTrue(svcRes is AppResult.Success)
        assertEquals(2, (svcRes as AppResult.Success).data.items.size)

        // Offline fallback filters services by facility + ServiceType via cached_departments join
        server.enqueue(MockResponse().setResponseCode(502).setBody("{}"))
        val offlineEmerg = repository.getServices(facilityId = "fac-1", serviceType = ServiceType.EMERGENCY)
        assertTrue(offlineEmerg is AppResult.Success)
        val offlinePage = (offlineEmerg as AppResult.Success).data
        assertTrue(offlinePage.isFromCache)
        assertEquals(1, offlinePage.items.size)
        assertEquals(ServiceType.EMERGENCY, offlinePage.items.first().serviceType)

        // Pure DTO mapping check
        val mappedDept = DepartmentResponse("d9", "f9", "Maternity", null, true, "t1", "t2").toDomain()
        assertEquals("Maternity", mappedDept.departmentName)
        val mappedSvc = ServiceResponse("s9", "d9", "Antenatal Care", ServiceType.MATERNITY, 25.0, true, "t1", "t2").toDomain()
        assertEquals(ServiceType.MATERNITY, mappedSvc.serviceType)
        assertEquals(25.0, mappedSvc.averageConsultationMinutes, 0.01)
    }
}
