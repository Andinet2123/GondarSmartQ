package com.gondarsmartq.patient.data.models

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
enum class AppointmentStatus {
    @SerialName("BOOKED")
    BOOKED,

    @SerialName("CONFIRMED")
    CONFIRMED,

    @SerialName("CHECKED_IN")
    CHECKED_IN,

    @SerialName("COMPLETED")
    COMPLETED,

    @SerialName("CANCELLED")
    CANCELLED,

    @SerialName("NO_SHOW")
    NO_SHOW,
}

@Serializable
enum class QueuePriority {
    @SerialName("NORMAL")
    NORMAL,

    @SerialName("PRIORITY")
    PRIORITY,

    @SerialName("EMERGENCY")
    EMERGENCY,
}

@Serializable
enum class QueueStatus {
    @SerialName("WAITING")
    WAITING,

    @SerialName("CALLED")
    CALLED,

    @SerialName("IN_SERVICE")
    IN_SERVICE,

    @SerialName("COMPLETED")
    COMPLETED,

    @SerialName("SKIPPED")
    SKIPPED,

    @SerialName("CANCELLED")
    CANCELLED,
}

@Serializable
data class AppointmentCreateRequest(
    @SerialName("facility_id") val facilityId: String,
    @SerialName("department_id") val departmentId: String,
    @SerialName("service_id") val serviceId: String,
    @SerialName("provider_id") val providerId: String,
    @SerialName("scheduled_at") val scheduledAt: String,
    @SerialName("patient_notes") val patientNotes: String? = null,
)

@Serializable
data class AppointmentCancelRequest(
    @SerialName("cancellation_reason") val cancellationReason: String,
)

@Serializable
data class AppointmentRescheduleRequest(
    @SerialName("provider_id") val providerId: String? = null,
    @SerialName("scheduled_at") val scheduledAt: String,
    @SerialName("reason") val reason: String? = null,
)

@Serializable
data class AppointmentAuditLogResponse(
    @SerialName("id") val id: String,
    @SerialName("changed_by_user_id") val changedByUserId: String? = null,
    @SerialName("action") val action: String,
    @SerialName("from_status") val fromStatus: String? = null,
    @SerialName("to_status") val toStatus: String,
    @SerialName("previous_provider_id") val previousProviderId: String? = null,
    @SerialName("previous_scheduled_at") val previousScheduledAt: String? = null,
    @SerialName("notes") val notes: String? = null,
    @SerialName("created_at") val createdAt: String,
)

@Serializable
data class AppointmentResponse(
    @SerialName("id") val id: String,
    @SerialName("reference_number") val referenceNumber: String,
    @SerialName("patient_id") val patientId: String,
    @SerialName("patient_name") val patientName: String,
    @SerialName("facility_id") val facilityId: String,
    @SerialName("facility_name") val facilityName: String,
    @SerialName("department_id") val departmentId: String,
    @SerialName("department_name") val departmentName: String,
    @SerialName("service_id") val serviceId: String,
    @SerialName("service_name") val serviceName: String,
    @SerialName("provider_id") val providerId: String,
    @SerialName("provider_name") val providerName: String,
    @SerialName("scheduled_at") val scheduledAt: String,
    @SerialName("scheduled_end_at") val scheduledEndAt: String,
    @SerialName("scheduled_at_clinic") val scheduledAtClinic: String,
    @SerialName("patient_notes") val patientNotes: String? = null,
    @SerialName("status") val status: AppointmentStatus,
    @SerialName("cancellation_reason") val cancellationReason: String? = null,
    @SerialName("cancelled_at") val cancelledAt: String? = null,
    @SerialName("checked_in_at") val checkedInAt: String? = null,
    @SerialName("completed_at") val completedAt: String? = null,
    @SerialName("created_at") val createdAt: String,
    @SerialName("updated_at") val updatedAt: String,
    @SerialName("audit_logs") val auditLogs: List<AppointmentAuditLogResponse> = emptyList(),
)

@Serializable
data class QueueCheckInRequest(
    @SerialName("appointment_id") val appointmentId: String,
)

@Serializable
data class PatientQueueTicketResponse(
    @SerialName("id") val id: String,
    @SerialName("ticket_number") val ticketNumber: String,
    @SerialName("facility_id") val facilityId: String,
    @SerialName("facility_name") val facilityName: String,
    @SerialName("department_id") val departmentId: String,
    @SerialName("department_name") val departmentName: String,
    @SerialName("service_id") val serviceId: String,
    @SerialName("service_name") val serviceName: String,
    @SerialName("service_type") val serviceType: ServiceType,
    @SerialName("provider_id") val providerId: String? = null,
    @SerialName("provider_name") val providerName: String? = null,
    @SerialName("appointment_id") val appointmentId: String? = null,
    @SerialName("queue_date") val queueDate: String,
    @SerialName("queue_number") val queueNumber: Int,
    @SerialName("priority") val priority: QueuePriority,
    @SerialName("status") val status: QueueStatus,
    @SerialName("is_walk_in") val isWalkIn: Boolean,
    @SerialName("emergency_escalated") val emergencyEscalated: Boolean,
    @SerialName("emergency_guidance") val emergencyGuidance: String? = null,
    @SerialName("queue_position") val queuePosition: Int? = null,
    @SerialName("queue_ahead") val queueAhead: Int,
    @SerialName("called") val called: Boolean,
    @SerialName("checked_in_at") val checkedInAt: String,
    @SerialName("called_at") val calledAt: String? = null,
    @SerialName("service_started_at") val serviceStartedAt: String? = null,
    @SerialName("completed_at") val completedAt: String? = null,
    @SerialName("cancelled_at") val cancelledAt: String? = null,
)

@Serializable
data class QueuePositionResponse(
    @SerialName("ticket_id") val ticketId: String,
    @SerialName("ticket_number") val ticketNumber: String,
    @SerialName("status") val status: QueueStatus,
    @SerialName("priority") val priority: QueuePriority,
    @SerialName("queue_date") val queueDate: String,
    @SerialName("queue_position") val queuePosition: Int? = null,
    @SerialName("queue_ahead") val queueAhead: Int,
    @SerialName("called") val called: Boolean,
    @SerialName("emergency_escalated") val emergencyEscalated: Boolean,
    @SerialName("emergency_guidance") val emergencyGuidance: String? = null,
    @SerialName("update_mechanism") val updateMechanism: String = "polling",
    @SerialName("checked_in_at") val checkedInAt: String,
)

@Serializable
data class WaitingTimeEstimateResponse(
    @SerialName("ticket_id") val ticketId: String,
    @SerialName("ticket_number") val ticketNumber: String,
    @SerialName("queue_status") val queueStatus: QueueStatus,
    @SerialName("queue_position") val queuePosition: Int? = null,
    @SerialName("queue_ahead") val queueAhead: Int,
    @SerialName("estimated_wait_minutes") val estimatedWaitMinutes: Double? = null,
    @SerialName("unit") val unit: String = "minutes",
    @SerialName("prediction_status") val predictionStatus: String,
    @SerialName("is_ai_prediction") val isAiPrediction: Boolean,
    @SerialName("model_version") val modelVersion: String? = null,
    @SerialName("data_source") val dataSource: String? = null,
    @SerialName("generated_at") val generatedAt: String,
    @SerialName("disclaimer") val disclaimer: String,
    @SerialName("emergency_guidance") val emergencyGuidance: String? = null,
)
