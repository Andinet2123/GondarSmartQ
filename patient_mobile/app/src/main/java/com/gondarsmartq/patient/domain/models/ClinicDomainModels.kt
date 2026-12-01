package com.gondarsmartq.patient.domain.models

import com.gondarsmartq.patient.data.models.ServiceType

data class Facility(
    val id: String,
    val facilityName: String,
    val address: String,
    val contactPhone: String,
    val isActive: Boolean,
    val createdAt: String,
    val updatedAt: String,
)

data class Department(
    val id: String,
    val facilityId: String,
    val departmentName: String,
    val description: String?,
    val isActive: Boolean,
    val createdAt: String,
    val updatedAt: String,
)

data class MedicalService(
    val id: String,
    val departmentId: String,
    val serviceName: String,
    val serviceType: ServiceType,
    val averageConsultationMinutes: Double,
    val isActive: Boolean,
    val createdAt: String,
    val updatedAt: String,
)

data class PagedDirectoryResult<T>(
    val items: List<T>,
    val total: Int,
    val skip: Int,
    val limit: Int,
    val isFromCache: Boolean = false,
    val cachedAtEpochMs: Long? = null,
)

data class ItemDetailResult<T>(
    val item: T,
    val isFromCache: Boolean = false,
    val cachedAtEpochMs: Long? = null,
)
