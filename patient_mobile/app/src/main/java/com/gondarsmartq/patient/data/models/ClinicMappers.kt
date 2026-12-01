package com.gondarsmartq.patient.data.models

import com.gondarsmartq.patient.core.database.CachedDepartmentEntity
import com.gondarsmartq.patient.core.database.CachedFacilityEntity
import com.gondarsmartq.patient.core.database.CachedServiceEntity
import com.gondarsmartq.patient.domain.models.Department
import com.gondarsmartq.patient.domain.models.Facility
import com.gondarsmartq.patient.domain.models.MedicalService
import java.time.Instant

object CacheFreshnessPolicy {
    /**
     * Prevents stale API responses from overwriting newer locally cached entries.
     * Blank timestamps (e.g. legacy schema v1 migrated rows) are always treated as replaceable.
     */
    fun shouldReplace(existingUpdatedAt: String?, incomingUpdatedAt: String): Boolean {
        if (existingUpdatedAt.isNullOrBlank()) return true
        val existingInstant = runCatching { Instant.parse(existingUpdatedAt) }.getOrNull() ?: return true
        val incomingInstant = runCatching { Instant.parse(incomingUpdatedAt) }.getOrNull() ?: return true
        return !incomingInstant.isBefore(existingInstant)
    }
}

fun FacilityResponse.toDomain(): Facility = Facility(
    id = id,
    facilityName = facilityName,
    address = address,
    contactPhone = contactPhone,
    isActive = isActive,
    createdAt = createdAt,
    updatedAt = updatedAt,
)

fun Facility.toEntity(cachedAtEpochMs: Long): CachedFacilityEntity = CachedFacilityEntity(
    id = id,
    facilityName = facilityName,
    address = address,
    contactPhone = contactPhone,
    isActive = isActive,
    createdAt = createdAt,
    updatedAt = updatedAt,
    cachedAtEpochMs = cachedAtEpochMs,
)

fun CachedFacilityEntity.toDomain(): Facility = Facility(
    id = id,
    facilityName = facilityName,
    address = address,
    contactPhone = contactPhone,
    isActive = isActive,
    createdAt = createdAt,
    updatedAt = updatedAt,
)

fun DepartmentResponse.toDomain(): Department = Department(
    id = id,
    facilityId = facilityId,
    departmentName = departmentName,
    description = description,
    isActive = isActive,
    createdAt = createdAt,
    updatedAt = updatedAt,
)

fun Department.toEntity(cachedAtEpochMs: Long): CachedDepartmentEntity = CachedDepartmentEntity(
    id = id,
    facilityId = facilityId,
    departmentName = departmentName,
    description = description,
    isActive = isActive,
    createdAt = createdAt,
    updatedAt = updatedAt,
    cachedAtEpochMs = cachedAtEpochMs,
)

fun CachedDepartmentEntity.toDomain(): Department = Department(
    id = id,
    facilityId = facilityId,
    departmentName = departmentName,
    description = description,
    isActive = isActive,
    createdAt = createdAt,
    updatedAt = updatedAt,
)

fun ServiceResponse.toDomain(): MedicalService = MedicalService(
    id = id,
    departmentId = departmentId,
    serviceName = serviceName,
    serviceType = serviceType,
    averageConsultationMinutes = averageConsultationMinutes,
    isActive = isActive,
    createdAt = createdAt,
    updatedAt = updatedAt,
)

fun MedicalService.toEntity(cachedAtEpochMs: Long): CachedServiceEntity = CachedServiceEntity(
    id = id,
    departmentId = departmentId,
    serviceName = serviceName,
    serviceType = serviceType.name,
    averageConsultationMinutes = averageConsultationMinutes,
    isActive = isActive,
    createdAt = createdAt,
    updatedAt = updatedAt,
    cachedAtEpochMs = cachedAtEpochMs,
)

fun CachedServiceEntity.toDomain(): MedicalService = MedicalService(
    id = id,
    departmentId = departmentId,
    serviceName = serviceName,
    serviceType = runCatching { ServiceType.valueOf(serviceType) }.getOrDefault(ServiceType.GENERAL),
    averageConsultationMinutes = averageConsultationMinutes,
    isActive = isActive,
    createdAt = createdAt,
    updatedAt = updatedAt,
)
