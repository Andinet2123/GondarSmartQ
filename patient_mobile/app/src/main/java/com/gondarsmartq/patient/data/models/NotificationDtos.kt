package com.gondarsmartq.patient.data.models

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
enum class NotificationType {
    @SerialName("APPOINTMENT_CONFIRMATION")
    APPOINTMENT_CONFIRMATION,

    @SerialName("APPOINTMENT_REMINDER")
    APPOINTMENT_REMINDER,

    @SerialName("QUEUE_CHECKED_IN")
    QUEUE_CHECKED_IN,

    @SerialName("QUEUE_TURN_APPROACHING")
    QUEUE_TURN_APPROACHING,

    @SerialName("QUEUE_CALLED")
    QUEUE_CALLED,

    @SerialName("QUEUE_SKIPPED")
    QUEUE_SKIPPED,

    @SerialName("APPOINTMENT_CANCELLED")
    APPOINTMENT_CANCELLED,

    @SerialName("APPOINTMENT_RESCHEDULED")
    APPOINTMENT_RESCHEDULED,
}

@Serializable
enum class NotificationChannel {
    @SerialName("SMS")
    SMS,
}

@Serializable
enum class NotificationStatus {
    @SerialName("PENDING")
    PENDING,

    @SerialName("SUBMITTED")
    SUBMITTED,

    @SerialName("DELIVERED")
    DELIVERED,

    @SerialName("FAILED")
    FAILED,

    @SerialName("SUPPRESSED")
    SUPPRESSED,
}

@Serializable
data class NotificationResponse(
    @SerialName("id") val id: String,
    @SerialName("notification_type") val notificationType: NotificationType,
    @SerialName("channel") val channel: NotificationChannel,
    @SerialName("recipient_phone") val recipientPhone: String,
    @SerialName("patient_id") val patientId: String,
    @SerialName("facility_id") val facilityId: String? = null,
    @SerialName("appointment_id") val appointmentId: String? = null,
    @SerialName("queue_ticket_id") val queueTicketId: String? = null,
    @SerialName("template_id") val templateId: String,
    @SerialName("message_body") val messageBody: String,
    @SerialName("status") val status: NotificationStatus,
    @SerialName("provider_name") val providerName: String? = null,
    @SerialName("provider_message_ref") val providerMessageRef: String? = null,
    @SerialName("attempt_count") val attemptCount: Int,
    @SerialName("max_attempts") val maxAttempts: Int,
    @SerialName("created_at") val createdAt: String,
    @SerialName("updated_at") val updatedAt: String,
)

@Serializable
data class NotificationPreferenceResponse(
    @SerialName("user_id") val userId: String,
    @SerialName("sms_opted_in") val smsOptedIn: Boolean,
    @SerialName("sms_opted_out") val smsOptedOut: Boolean,
    @SerialName("allow_essential_operational_sms") val allowEssentialOperationalSms: Boolean,
    @SerialName("allow_informational_sms") val allowInformationalSms: Boolean,
    @SerialName("quiet_hours_enabled") val quietHoursEnabled: Boolean,
    @SerialName("consent_updated_at") val consentUpdatedAt: String? = null,
)

@Serializable
data class NotificationPreferenceUpdate(
    @SerialName("sms_opted_in") val smsOptedIn: Boolean = false,
    @SerialName("sms_opted_out") val smsOptedOut: Boolean = false,
    @SerialName("allow_essential_operational_sms") val allowEssentialOperationalSms: Boolean = true,
    @SerialName("allow_informational_sms") val allowInformationalSms: Boolean = false,
    @SerialName("quiet_hours_enabled") val quietHoursEnabled: Boolean = false,
)
