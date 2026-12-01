package com.gondarsmartq.patient.data.models

import com.gondarsmartq.patient.domain.models.Appointment
import com.gondarsmartq.patient.domain.models.AppointmentAuditLog
import com.gondarsmartq.patient.domain.models.AvailabilityResult
import com.gondarsmartq.patient.domain.models.AvailableSlot

fun AvailableSlotDto.toDomain(): AvailableSlot = AvailableSlot(
    providerId = providerId,
    providerName = providerName,
    departmentId = departmentId,
    facilityId = facilityId,
    startAtClinic = startAtClinic,
    endAtClinic = endAtClinic,
    startAtUtc = startAtUtc,
    slotDurationMinutes = slotDurationMinutes,
)

fun AvailabilityQueryResponse.toDomain(): AvailabilityResult = AvailabilityResult(
    date = date,
    timezone = timezone,
    emergencyNotice = emergencyNotice,
    slots = slots.map { it.toDomain() },
)

fun AppointmentAuditLogResponse.toDomain(): AppointmentAuditLog = AppointmentAuditLog(
    id = id,
    action = action,
    fromStatus = fromStatus,
    toStatus = toStatus,
    notes = notes,
    createdAt = createdAt,
)

fun AppointmentResponse.toDomain(): Appointment = Appointment(
    id = id,
    referenceNumber = referenceNumber,
    patientId = patientId,
    patientName = patientName,
    facilityId = facilityId,
    facilityName = facilityName,
    departmentId = departmentId,
    departmentName = departmentName,
    serviceId = serviceId,
    serviceName = serviceName,
    providerId = providerId,
    providerName = providerName,
    scheduledAtUtc = scheduledAt,
    scheduledEndAtUtc = scheduledEndAt,
    scheduledAtClinic = scheduledAtClinic,
    patientNotes = patientNotes,
    status = status,
    cancellationReason = cancellationReason,
    cancelledAt = cancelledAt,
    checkedInAt = checkedInAt,
    completedAt = completedAt,
    createdAt = createdAt,
    updatedAt = updatedAt,
    auditLogs = auditLogs.map { it.toDomain() },
)
