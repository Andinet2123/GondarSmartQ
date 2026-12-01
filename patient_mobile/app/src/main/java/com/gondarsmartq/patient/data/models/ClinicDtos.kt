package com.gondarsmartq.patient.data.models

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
enum class ServiceType {
    @SerialName("GENERAL")
    GENERAL,

    @SerialName("PEDIATRIC")
    PEDIATRIC,

    @SerialName("MATERNITY")
    MATERNITY,

    @SerialName("EMERGENCY")
    EMERGENCY,
}

@Serializable
data class PaginatedResponse<T>(
    @SerialName("items") val items: List<T>,
    @SerialName("total") val total: Int,
    @SerialName("skip") val skip: Int,
    @SerialName("limit") val limit: Int,
)

@Serializable
data class FacilityResponse(
    @SerialName("id") val id: String,
    @SerialName("facility_name") val facilityName: String,
    @SerialName("address") val address: String,
    @SerialName("contact_phone") val contactPhone: String,
    @SerialName("is_active") val isActive: Boolean,
    @SerialName("created_at") val createdAt: String,
    @SerialName("updated_at") val updatedAt: String,
)

@Serializable
data class DepartmentResponse(
    @SerialName("id") val id: String,
    @SerialName("facility_id") val facilityId: String,
    @SerialName("department_name") val departmentName: String,
    @SerialName("description") val description: String? = null,
    @SerialName("is_active") val isActive: Boolean,
    @SerialName("created_at") val createdAt: String,
    @SerialName("updated_at") val updatedAt: String,
)

@Serializable
data class ServiceResponse(
    @SerialName("id") val id: String,
    @SerialName("department_id") val departmentId: String,
    @SerialName("service_name") val serviceName: String,
    @SerialName("service_type") val serviceType: ServiceType,
    @SerialName("average_consultation_minutes") val averageConsultationMinutes: Double,
    @SerialName("is_active") val isActive: Boolean,
    @SerialName("created_at") val createdAt: String,
    @SerialName("updated_at") val updatedAt: String,
)

@Serializable
data class ProviderResponse(
    @SerialName("id") val id: String,
    @SerialName("user_id") val userId: String,
    @SerialName("department_id") val departmentId: String,
    @SerialName("facility_id") val facilityId: String,
    @SerialName("full_name") val fullName: String,
    @SerialName("department_name") val departmentName: String,
    @SerialName("facility_name") val facilityName: String,
    @SerialName("is_active") val isActive: Boolean,
    @SerialName("created_at") val createdAt: String,
    @SerialName("updated_at") val updatedAt: String,
)

@Serializable
data class AvailableSlotDto(
    @SerialName("provider_id") val providerId: String,
    @SerialName("provider_name") val providerName: String,
    @SerialName("department_id") val departmentId: String,
    @SerialName("facility_id") val facilityId: String,
    @SerialName("start_at_clinic") val startAtClinic: String,
    @SerialName("end_at_clinic") val endAtClinic: String,
    @SerialName("start_at_utc") val startAtUtc: String,
    @SerialName("slot_duration_minutes") val slotDurationMinutes: Int,
)

@Serializable
data class AvailabilityQueryResponse(
    @SerialName("date") val date: String,
    @SerialName("timezone") val timezone: String = "Africa/Addis_Ababa",
    @SerialName("emergency_notice") val emergencyNotice: String? = null,
    @SerialName("slots") val slots: List<AvailableSlotDto> = emptyList(),
)
