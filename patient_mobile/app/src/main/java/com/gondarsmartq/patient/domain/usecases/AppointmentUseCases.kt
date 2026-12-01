package com.gondarsmartq.patient.domain.usecases

import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.data.models.AppointmentStatus
import com.gondarsmartq.patient.domain.models.Appointment
import com.gondarsmartq.patient.domain.models.AvailabilityResult
import com.gondarsmartq.patient.domain.models.PagedAppointmentsResult
import com.gondarsmartq.patient.domain.repositories.AppointmentRepository
import javax.inject.Inject

class QueryAvailabilityUseCase @Inject constructor(
    private val appointmentRepository: AppointmentRepository,
) {
    suspend operator fun invoke(
        dateIso: String,
        facilityId: String? = null,
        departmentId: String? = null,
        serviceId: String? = null,
        providerId: String? = null,
    ): AppResult<AvailabilityResult> = appointmentRepository.queryAvailability(
        dateIso = dateIso,
        facilityId = facilityId,
        departmentId = departmentId,
        serviceId = serviceId,
        providerId = providerId,
    )
}

class BookAppointmentUseCase @Inject constructor(
    private val appointmentRepository: AppointmentRepository,
) {
    suspend operator fun invoke(
        facilityId: String,
        departmentId: String,
        serviceId: String,
        providerId: String,
        scheduledAtIso: String,
        patientNotes: String? = null,
    ): AppResult<Appointment> = appointmentRepository.bookAppointment(
        facilityId = facilityId,
        departmentId = departmentId,
        serviceId = serviceId,
        providerId = providerId,
        scheduledAtIso = scheduledAtIso,
        patientNotes = patientNotes,
    )
}

class GetMyAppointmentsUseCase @Inject constructor(
    private val appointmentRepository: AppointmentRepository,
) {
    suspend operator fun invoke(
        skip: Int = 0,
        limit: Int = 20,
        status: AppointmentStatus? = null,
    ): AppResult<PagedAppointmentsResult> = appointmentRepository.getMyAppointments(
        skip = skip,
        limit = limit,
        status = status,
    )
}

class GetAppointmentDetailsUseCase @Inject constructor(
    private val appointmentRepository: AppointmentRepository,
) {
    suspend operator fun invoke(appointmentId: String): AppResult<Appointment> =
        appointmentRepository.getAppointmentDetails(appointmentId)
}

class CancelAppointmentUseCase @Inject constructor(
    private val appointmentRepository: AppointmentRepository,
) {
    suspend operator fun invoke(
        appointmentId: String,
        cancellationReason: String,
    ): AppResult<Appointment> = appointmentRepository.cancelAppointment(
        appointmentId = appointmentId,
        cancellationReason = cancellationReason,
    )
}

class RescheduleAppointmentUseCase @Inject constructor(
    private val appointmentRepository: AppointmentRepository,
) {
    suspend operator fun invoke(
        appointmentId: String,
        providerId: String? = null,
        scheduledAtIso: String,
        reason: String? = null,
    ): AppResult<Appointment> = appointmentRepository.rescheduleAppointment(
        appointmentId = appointmentId,
        providerId = providerId,
        scheduledAtIso = scheduledAtIso,
        reason = reason,
    )
}
