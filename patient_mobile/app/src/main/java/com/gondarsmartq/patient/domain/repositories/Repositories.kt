package com.gondarsmartq.patient.domain.repositories

import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.data.models.ServiceType
import com.gondarsmartq.patient.data.models.UserResponse
import com.gondarsmartq.patient.domain.models.AuthSessionState
import com.gondarsmartq.patient.domain.models.Department
import com.gondarsmartq.patient.domain.models.Facility
import com.gondarsmartq.patient.domain.models.HealthStatusSnapshot
import com.gondarsmartq.patient.domain.models.ItemDetailResult
import com.gondarsmartq.patient.domain.models.LogoutResult
import com.gondarsmartq.patient.domain.models.MedicalService
import com.gondarsmartq.patient.domain.models.PagedDirectoryResult
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.StateFlow

interface SystemHealthRepository {
    suspend fun checkBackendHealth(): AppResult<HealthStatusSnapshot>
}

interface PreferencesRepository {
    fun observeOnboardingCompleted(): Flow<Boolean>
    fun observeDebugServerBaseUrl(): Flow<String?>
    suspend fun markOnboardingCompleted()
    suspend fun saveDebugServerBaseUrl(url: String?)
}

interface AuthRepository {
    val sessionState: StateFlow<AuthSessionState>
    val pendingLoginIdentifier: StateFlow<String?>

    suspend fun register(
        fullName: String,
        phoneNumber: String,
        email: String?,
        password: String,
        passwordConfirm: String,
    ): AppResult<UserResponse>

    suspend fun login(
        identifier: String,
        password: String,
    ): AppResult<UserResponse>

    suspend fun restoreSession(): AuthSessionState

    suspend fun logout(): LogoutResult

    fun consumeSessionNotice()
    fun clearPendingLoginIdentifier()
}

interface ClinicRepository {
    suspend fun getFacilities(
        skip: Int = 0,
        limit: Int = 20,
        search: String? = null,
    ): AppResult<PagedDirectoryResult<Facility>>

    suspend fun getFacilityDetails(facilityId: String): AppResult<ItemDetailResult<Facility>>

    suspend fun getDepartments(
        facilityId: String? = null,
        skip: Int = 0,
        limit: Int = 50,
        search: String? = null,
    ): AppResult<PagedDirectoryResult<Department>>

    suspend fun getDepartmentDetails(departmentId: String): AppResult<ItemDetailResult<Department>>

    suspend fun getServices(
        facilityId: String? = null,
        departmentId: String? = null,
        serviceType: ServiceType? = null,
        skip: Int = 0,
        limit: Int = 50,
        search: String? = null,
    ): AppResult<PagedDirectoryResult<MedicalService>>

    suspend fun getServiceDetails(serviceId: String): AppResult<ItemDetailResult<MedicalService>>
}

interface AppointmentRepository {
    suspend fun queryAvailability(
        dateIso: String,
        facilityId: String? = null,
        departmentId: String? = null,
        serviceId: String? = null,
        providerId: String? = null,
    ): AppResult<com.gondarsmartq.patient.domain.models.AvailabilityResult>

    suspend fun bookAppointment(
        facilityId: String,
        departmentId: String,
        serviceId: String,
        providerId: String,
        scheduledAtIso: String,
        patientNotes: String? = null,
    ): AppResult<com.gondarsmartq.patient.domain.models.Appointment>

    suspend fun getMyAppointments(
        skip: Int = 0,
        limit: Int = 20,
        status: com.gondarsmartq.patient.data.models.AppointmentStatus? = null,
    ): AppResult<com.gondarsmartq.patient.domain.models.PagedAppointmentsResult>

    suspend fun getAppointmentDetails(
        appointmentId: String,
    ): AppResult<com.gondarsmartq.patient.domain.models.Appointment>

    suspend fun cancelAppointment(
        appointmentId: String,
        cancellationReason: String,
    ): AppResult<com.gondarsmartq.patient.domain.models.Appointment>

    suspend fun rescheduleAppointment(
        appointmentId: String,
        providerId: String? = null,
        scheduledAtIso: String,
        reason: String? = null,
    ): AppResult<com.gondarsmartq.patient.domain.models.Appointment>
}
