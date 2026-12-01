package com.gondarsmartq.patient.data.local

import com.gondarsmartq.patient.core.database.DepartmentCacheDao
import com.gondarsmartq.patient.core.database.FacilityCacheDao
import com.gondarsmartq.patient.core.database.ServiceCacheDao
import com.gondarsmartq.patient.data.models.CacheFreshnessPolicy
import com.gondarsmartq.patient.data.models.ServiceType
import com.gondarsmartq.patient.data.models.toDomain
import com.gondarsmartq.patient.data.models.toEntity
import com.gondarsmartq.patient.domain.models.Department
import com.gondarsmartq.patient.domain.models.Facility
import com.gondarsmartq.patient.domain.models.ItemDetailResult
import com.gondarsmartq.patient.domain.models.MedicalService
import com.gondarsmartq.patient.domain.models.PagedDirectoryResult
import javax.inject.Inject

/**
 * Safe Room cache wrapper for clinics, departments, and medical services.
 * All DB errors are caught safely so cache hiccups never break online browsing.
 */
class ClinicLocalDataSource @Inject constructor(
    private val facilityCacheDao: FacilityCacheDao,
    private val departmentCacheDao: DepartmentCacheDao,
    private val serviceCacheDao: ServiceCacheDao,
) {
    suspend fun saveFacilities(items: List<Facility>, cachedAtEpochMs: Long = System.currentTimeMillis()) {
        if (items.isEmpty()) return
        runCatching {
            val existingById = facilityCacheDao.getFacilitiesByIds(items.map { it.id })
                .associateBy { it.id }
            val toPersist = items.filter { incoming ->
                CacheFreshnessPolicy.shouldReplace(existingById[incoming.id]?.updatedAt, incoming.updatedAt)
            }.map { it.toEntity(cachedAtEpochMs) }
            if (toPersist.isNotEmpty()) {
                facilityCacheDao.upsertAll(toPersist)
            }
        }
    }

    suspend fun getCachedFacilities(
        skip: Int,
        limit: Int,
        search: String?,
    ): PagedDirectoryResult<Facility>? = runCatching {
        val all = facilityCacheDao.getActiveFacilities()
        if (all.isEmpty()) return null
        val latestTimestamp = all.maxOf { it.cachedAtEpochMs }
        val q = search?.trim()?.lowercase().orEmpty()
        val filtered = if (q.isEmpty()) {
            all
        } else {
            all.filter {
                it.facilityName.lowercase().contains(q) || it.address.lowercase().contains(q)
            }
        }
        val sliced = filtered.drop(skip.coerceAtLeast(0)).take(limit.coerceAtLeast(1))
        PagedDirectoryResult(
            items = sliced.map { it.toDomain() },
            total = filtered.size,
            skip = skip,
            limit = limit,
            isFromCache = true,
            cachedAtEpochMs = latestTimestamp,
        )
    }.getOrNull()

    suspend fun getCachedFacility(facilityId: String): ItemDetailResult<Facility>? = runCatching {
        facilityCacheDao.getFacilityById(facilityId)?.let { entity ->
            ItemDetailResult(
                item = entity.toDomain(),
                isFromCache = true,
                cachedAtEpochMs = entity.cachedAtEpochMs,
            )
        }
    }.getOrNull()

    suspend fun saveDepartments(items: List<Department>, cachedAtEpochMs: Long = System.currentTimeMillis()) {
        if (items.isEmpty()) return
        runCatching {
            val existingById = departmentCacheDao.getDepartmentsByIds(items.map { it.id })
                .associateBy { it.id }
            val toPersist = items.filter { incoming ->
                CacheFreshnessPolicy.shouldReplace(existingById[incoming.id]?.updatedAt, incoming.updatedAt)
            }.map { it.toEntity(cachedAtEpochMs) }
            if (toPersist.isNotEmpty()) {
                departmentCacheDao.upsertAll(toPersist)
            }
        }
    }

    suspend fun getCachedDepartments(
        facilityId: String?,
        skip: Int,
        limit: Int,
        search: String?,
    ): PagedDirectoryResult<Department>? = runCatching {
        val base = if (facilityId != null) {
            departmentCacheDao.getActiveDepartmentsByFacility(facilityId)
        } else {
            departmentCacheDao.getAllActiveDepartments()
        }
        if (base.isEmpty()) return null
        val latestTimestamp = base.maxOf { it.cachedAtEpochMs }
        val q = search?.trim()?.lowercase().orEmpty()
        val filtered = if (q.isEmpty()) {
            base
        } else {
            base.filter {
                it.departmentName.lowercase().contains(q) ||
                    (it.description?.lowercase()?.contains(q) == true)
            }
        }
        val sliced = filtered.drop(skip.coerceAtLeast(0)).take(limit.coerceAtLeast(1))
        PagedDirectoryResult(
            items = sliced.map { it.toDomain() },
            total = filtered.size,
            skip = skip,
            limit = limit,
            isFromCache = true,
            cachedAtEpochMs = latestTimestamp,
        )
    }.getOrNull()

    suspend fun getCachedDepartment(departmentId: String): ItemDetailResult<Department>? = runCatching {
        departmentCacheDao.getDepartmentById(departmentId)?.let { entity ->
            ItemDetailResult(
                item = entity.toDomain(),
                isFromCache = true,
                cachedAtEpochMs = entity.cachedAtEpochMs,
            )
        }
    }.getOrNull()

    suspend fun saveServices(items: List<MedicalService>, cachedAtEpochMs: Long = System.currentTimeMillis()) {
        if (items.isEmpty()) return
        runCatching {
            val existingById = serviceCacheDao.getServicesByIds(items.map { it.id })
                .associateBy { it.id }
            val toPersist = items.filter { incoming ->
                CacheFreshnessPolicy.shouldReplace(existingById[incoming.id]?.updatedAt, incoming.updatedAt)
            }.map { it.toEntity(cachedAtEpochMs) }
            if (toPersist.isNotEmpty()) {
                serviceCacheDao.upsertAll(toPersist)
            }
        }
    }

    suspend fun getCachedServices(
        facilityId: String?,
        departmentId: String?,
        serviceType: ServiceType?,
        skip: Int,
        limit: Int,
        search: String?,
    ): PagedDirectoryResult<MedicalService>? = runCatching {
        val base = when {
            departmentId != null -> serviceCacheDao.getActiveServicesByDepartment(departmentId)
            facilityId != null -> serviceCacheDao.getActiveServicesByFacility(facilityId)
            else -> serviceCacheDao.getAllActiveServices()
        }
        if (base.isEmpty()) return null
        val latestTimestamp = base.maxOf { it.cachedAtEpochMs }
        val q = search?.trim()?.lowercase().orEmpty()
        val filtered = base.filter { svc ->
            val typeMatch = serviceType == null || svc.serviceType == serviceType.name
            val textMatch = q.isEmpty() || svc.serviceName.lowercase().contains(q)
            typeMatch && textMatch
        }
        val sliced = filtered.drop(skip.coerceAtLeast(0)).take(limit.coerceAtLeast(1))
        PagedDirectoryResult(
            items = sliced.map { it.toDomain() },
            total = filtered.size,
            skip = skip,
            limit = limit,
            isFromCache = true,
            cachedAtEpochMs = latestTimestamp,
        )
    }.getOrNull()

    suspend fun getCachedService(serviceId: String): ItemDetailResult<MedicalService>? = runCatching {
        serviceCacheDao.getServiceById(serviceId)?.let { entity ->
            ItemDetailResult(
                item = entity.toDomain(),
                isFromCache = true,
                cachedAtEpochMs = entity.cachedAtEpochMs,
            )
        }
    }.getOrNull()
}
