package com.gondarsmartq.patient.domain.models

import com.gondarsmartq.patient.data.models.AppointmentStatus

data class AvailableSlot(
    val providerId: String,
    val providerName: String,
    val departmentId: String,
    val facilityId: String,
    val startAtClinic: String,
    val endAtClinic: String,
    val startAtUtc: String,
    val slotDurationMinutes: Int,
)

data class AvailabilityResult(
    val date: String,
    val timezone: String,
    val emergencyNotice: String?,
    val slots: List<AvailableSlot>,
)

data class AppointmentAuditLog(
    val id: String,
    val action: String,
    val fromStatus: String?,
    val toStatus: String,
    val notes: String?,
    val createdAt: String,
)

data class Appointment(
    val id: String,
    val referenceNumber: String,
    val patientId: String,
    val patientName: String,
    val facilityId: String,
    val facilityName: String,
    val departmentId: String,
    val departmentName: String,
    val serviceId: String,
    val serviceName: String,
    val providerId: String,
    val providerName: String,
    val scheduledAtUtc: String,
    val scheduledEndAtUtc: String,
    val scheduledAtClinic: String,
    val patientNotes: String?,
    val status: AppointmentStatus,
    val cancellationReason: String?,
    val cancelledAt: String?,
    val checkedInAt: String?,
    val completedAt: String?,
    val createdAt: String,
    val updatedAt: String,
    val auditLogs: List<AppointmentAuditLog>,
) {
    val canCancel: Boolean
        get() = status == AppointmentStatus.BOOKED || status == AppointmentStatus.CONFIRMED

    val canReschedule: Boolean
        get() = status == AppointmentStatus.BOOKED || status == AppointmentStatus.CONFIRMED
}

data class PagedAppointmentsResult(
    val items: List<Appointment>,
    val total: Int,
    val skip: Int,
    val limit: Int,
)
