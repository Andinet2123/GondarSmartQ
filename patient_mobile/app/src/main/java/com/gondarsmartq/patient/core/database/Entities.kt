package com.gondarsmartq.patient.core.database

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "cached_facilities")
data class CachedFacilityEntity(
    @PrimaryKey val id: String,
    val facilityName: String,
    val address: String,
    val contactPhone: String,
    val isActive: Boolean,
    val createdAt: String = "",
    val updatedAt: String = "",
    val cachedAtEpochMs: Long,
)

@Entity(tableName = "cached_departments")
data class CachedDepartmentEntity(
    @PrimaryKey val id: String,
    val facilityId: String,
    val departmentName: String,
    val description: String? = null,
    val isActive: Boolean,
    val createdAt: String = "",
    val updatedAt: String = "",
    val cachedAtEpochMs: Long,
)

@Entity(tableName = "cached_services")
data class CachedServiceEntity(
    @PrimaryKey val id: String,
    val departmentId: String,
    val serviceName: String,
    val serviceType: String,
    val averageConsultationMinutes: Double,
    val isActive: Boolean,
    val createdAt: String = "",
    val updatedAt: String = "",
    val cachedAtEpochMs: Long,
)

@Entity(tableName = "cached_queue_snapshots")
data class CachedQueueSnapshotEntity(
    @PrimaryKey val ticketId: String,
    val ticketNumber: String,
    val facilityName: String,
    val departmentName: String,
    val serviceName: String,
    val queueNumber: Int,
    val status: String,
    val queueAhead: Int,
    val checkedInAt: String,
    val cachedAtEpochMs: Long,
)
