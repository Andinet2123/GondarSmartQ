package com.gondarsmartq.patient.data.repositories

import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.data.models.AppointmentCreateRequest
import com.gondarsmartq.patient.data.models.AppointmentStatus
import com.gondarsmartq.patient.data.models.toDomain
import com.gondarsmartq.patient.data.remote.RemoteAppointmentDataSource
import com.gondarsmartq.patient.domain.models.Appointment
import com.gondarsmartq.patient.domain.models.AvailabilityResult
import com.gondarsmartq.patient.domain.models.PagedAppointmentsResult
import com.gondarsmartq.patient.domain.repositories.AppointmentRepository
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class AppointmentRepositoryImpl @Inject constructor(
    private val remoteDataSource: RemoteAppointmentDataSource,
) : AppointmentRepository {

    override suspend fun queryAvailability(
        dateIso: String,
        facilityId: String?,
        departmentId: String?,
        serviceId: String?,
        providerId: String?,
    ): AppResult<AvailabilityResult> {
        return when (
            val result = remoteDataSource.queryAvailability(
                dateIso = dateIso,
                facilityId = facilityId,
                departmentId = departmentId,
                serviceId = serviceId,
                providerId = providerId,
            )
        ) {
            is AppResult.Success -> AppResult.Success(result.data.toDomain())
            is AppResult.Error -> result
        }
    }

    override suspend fun bookAppointment(
        facilityId: String,
        departmentId: String,
        serviceId: String,
        providerId: String,
        scheduledAtIso: String,
        patientNotes: String?,
    ): AppResult<Appointment> {
        val request = AppointmentCreateRequest(
            facilityId = facilityId,
            departmentId = departmentId,
            serviceId = serviceId,
            providerId = providerId,
            scheduledAt = scheduledAtIso,
            patientNotes = patientNotes?.trim()?.takeIf { it.isNotEmpty() },
        )
        return when (val result = remoteDataSource.createAppointment(request)) {
            is AppResult.Success -> AppResult.Success(result.data.toDomain())
            is AppResult.Error -> result
        }
    }

    override suspend fun getMyAppointments(
        skip: Int,
        limit: Int,
        status: AppointmentStatus?,
    ): AppResult<PagedAppointmentsResult> {
        return when (val result = remoteDataSource.getMyAppointments(skip, limit, status)) {
            is AppResult.Success -> AppResult.Success(
                PagedAppointmentsResult(
                    items = result.data.items.map { it.toDomain() },
                    total = result.data.total,
                    skip = result.data.skip,
                    limit = result.data.limit,
                ),
            )
            is AppResult.Error -> result
        }
    }

    override suspend fun getAppointmentDetails(appointmentId: String): AppResult<Appointment> {
        return when (val result = remoteDataSource.getAppointment(appointmentId)) {
            is AppResult.Success -> AppResult.Success(result.data.toDomain())
            is AppResult.Error -> result
        }
    }

    override suspend fun cancelAppointment(
        appointmentId: String,
        cancellationReason: String,
    ): AppResult<Appointment> {
        return when (val result = remoteDataSource.cancelAppointment(appointmentId, cancellationReason)) {
            is AppResult.Success -> AppResult.Success(result.data.toDomain())
            is AppResult.Error -> result
        }
    }

    override suspend fun rescheduleAppointment(
        appointmentId: String,
        providerId: String?,
        scheduledAtIso: String,
        reason: String?,
    ): AppResult<Appointment> {
        return when (
            val result = remoteDataSource.rescheduleAppointment(
                appointmentId = appointmentId,
                providerId = providerId,
                scheduledAt = scheduledAtIso,
                reason = reason,
            )
        ) {
            is AppResult.Success -> AppResult.Success(result.data.toDomain())
            is AppResult.Error -> result
        }
    }
}
