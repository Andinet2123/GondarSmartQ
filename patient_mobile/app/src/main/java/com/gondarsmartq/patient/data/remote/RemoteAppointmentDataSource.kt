package com.gondarsmartq.patient.data.remote

import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.network.AppointmentApiService
import com.gondarsmartq.patient.core.network.ClinicApiService
import com.gondarsmartq.patient.core.network.safeApiCall
import com.gondarsmartq.patient.data.models.AppointmentCancelRequest
import com.gondarsmartq.patient.data.models.AppointmentCreateRequest
import com.gondarsmartq.patient.data.models.AppointmentRescheduleRequest
import com.gondarsmartq.patient.data.models.AppointmentResponse
import com.gondarsmartq.patient.data.models.AppointmentStatus
import com.gondarsmartq.patient.data.models.AvailabilityQueryResponse
import com.gondarsmartq.patient.data.models.PaginatedResponse
import javax.inject.Inject

class RemoteAppointmentDataSource @Inject constructor(
    private val clinicApiService: ClinicApiService,
    private val appointmentApiService: AppointmentApiService,
) {
    suspend fun queryAvailability(
        dateIso: String,
        facilityId: String? = null,
        departmentId: String? = null,
        serviceId: String? = null,
        providerId: String? = null,
    ): AppResult<AvailabilityQueryResponse> = safeApiCall {
        clinicApiService.queryAvailability(
            dateIso = dateIso,
            facilityId = facilityId,
            departmentId = departmentId,
            serviceId = serviceId,
            providerId = providerId,
        )
    }

    suspend fun createAppointment(
        request: AppointmentCreateRequest,
    ): AppResult<AppointmentResponse> = safeApiCall {
        appointmentApiService.createAppointment(request)
    }

    suspend fun getMyAppointments(
        skip: Int,
        limit: Int,
        status: AppointmentStatus?,
    ): AppResult<PaginatedResponse<AppointmentResponse>> = safeApiCall {
        appointmentApiService.getMyAppointments(
            skip = skip,
            limit = limit,
            status = status?.name,
        )
    }

    suspend fun getAppointment(appointmentId: String): AppResult<AppointmentResponse> = safeApiCall {
        appointmentApiService.getAppointment(appointmentId)
    }

    suspend fun cancelAppointment(
        appointmentId: String,
        cancellationReason: String,
    ): AppResult<AppointmentResponse> = safeApiCall {
        appointmentApiService.cancelAppointment(
            appointmentId = appointmentId,
            request = AppointmentCancelRequest(cancellationReason = cancellationReason.trim()),
        )
    }

    suspend fun rescheduleAppointment(
        appointmentId: String,
        providerId: String?,
        scheduledAt: String,
        reason: String?,
    ): AppResult<AppointmentResponse> = safeApiCall {
        appointmentApiService.rescheduleAppointment(
            appointmentId = appointmentId,
            request = AppointmentRescheduleRequest(
                providerId = providerId,
                scheduledAt = scheduledAt,
                reason = reason?.trim()?.takeIf { it.isNotEmpty() },
            ),
        )
    }
}
