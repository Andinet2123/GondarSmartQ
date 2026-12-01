package com.gondarsmartq.patient

import androidx.lifecycle.SavedStateHandle
import com.gondarsmartq.patient.core.common.AppError
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.common.DateTimeFormatterUtil
import com.gondarsmartq.patient.core.navigation.ScreenRoute
import com.gondarsmartq.patient.data.models.AppointmentStatus
import com.gondarsmartq.patient.data.models.ServiceType
import com.gondarsmartq.patient.domain.models.Appointment
import com.gondarsmartq.patient.domain.models.AppointmentAuditLog
import com.gondarsmartq.patient.domain.models.AvailabilityResult
import com.gondarsmartq.patient.domain.models.AvailableSlot
import com.gondarsmartq.patient.domain.models.Department
import com.gondarsmartq.patient.domain.models.Facility
import com.gondarsmartq.patient.domain.models.ItemDetailResult
import com.gondarsmartq.patient.domain.models.MedicalService
import com.gondarsmartq.patient.domain.models.PagedAppointmentsResult
import com.gondarsmartq.patient.domain.models.PagedDirectoryResult
import com.gondarsmartq.patient.domain.repositories.AppointmentRepository
import com.gondarsmartq.patient.domain.repositories.ClinicRepository
import com.gondarsmartq.patient.domain.usecases.BookAppointmentUseCase
import com.gondarsmartq.patient.domain.usecases.CancelAppointmentUseCase
import com.gondarsmartq.patient.domain.usecases.GetAppointmentDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetDepartmentDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetDepartmentsUseCase
import com.gondarsmartq.patient.domain.usecases.GetFacilitiesUseCase
import com.gondarsmartq.patient.domain.usecases.GetFacilityDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetMyAppointmentsUseCase
import com.gondarsmartq.patient.domain.usecases.GetServiceDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetServicesUseCase
import com.gondarsmartq.patient.domain.usecases.QueryAvailabilityUseCase
import com.gondarsmartq.patient.domain.usecases.RescheduleAppointmentUseCase
import com.gondarsmartq.patient.features.appointments.AppointmentDetailViewModel
import com.gondarsmartq.patient.features.appointments.BookAppointmentViewModel
import com.gondarsmartq.patient.features.appointments.MyAppointmentsViewModel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.time.Instant
import java.time.temporal.ChronoUnit

private class FakeBookingClinicRepository : ClinicRepository {
    val facilities = listOf(
        Facility("fac-1", "Gondar Poly Clinic", "Arada Subcity", "+251581110001", true, "2026-11-28T08:00:00Z", "2026-12-01T08:00:00Z"),
    )
    val departments = listOf(
        Department("dept-1", "fac-1", "Outpatient", "OPD", true, "2026-11-28T08:00:00Z", "2026-12-01T08:00:00Z"),
    )
    val opdService = MedicalService("svc-1", "dept-1", "General Consultation", ServiceType.GENERAL, 20.0, true, "2026-11-28T08:00:00Z", "2026-12-01T08:00:00Z")
    val emergencyService = MedicalService("svc-emg", "dept-1", "Emergency Triage", ServiceType.EMERGENCY, 10.0, true, "2026-11-28T08:00:00Z", "2026-12-01T08:00:00Z")

    override suspend fun getFacilities(skip: Int, limit: Int, search: String?): AppResult<PagedDirectoryResult<Facility>> =
        AppResult.Success(PagedDirectoryResult(facilities, facilities.size, skip, limit))

    override suspend fun getFacilityDetails(facilityId: String): AppResult<ItemDetailResult<Facility>> =
        AppResult.Success(ItemDetailResult(facilities.first()))

    override suspend fun getDepartments(facilityId: String?, skip: Int, limit: Int, search: String?): AppResult<PagedDirectoryResult<Department>> =
        AppResult.Success(PagedDirectoryResult(departments, departments.size, skip, limit))

    override suspend fun getDepartmentDetails(departmentId: String): AppResult<ItemDetailResult<Department>> =
        AppResult.Success(ItemDetailResult(departments.first()))

    override suspend fun getServices(
        facilityId: String?,
        departmentId: String?,
        serviceType: ServiceType?,
        skip: Int,
        limit: Int,
        search: String?,
    ): AppResult<PagedDirectoryResult<MedicalService>> =
        AppResult.Success(PagedDirectoryResult(listOf(opdService, emergencyService), 2, skip, limit))

    override suspend fun getServiceDetails(serviceId: String): AppResult<ItemDetailResult<MedicalService>> =
        AppResult.Success(ItemDetailResult(if (serviceId == emergencyService.id) emergencyService else opdService))
}

private class FakeAppointmentRepository : AppointmentRepository {
    val futureDate = DateTimeFormatterUtil.clinicTodayDate().plusDays(1)
    private val futureStartUtc = Instant.now().plus(1, ChronoUnit.DAYS)
    private val futureStartClinic = futureStartUtc.atZone(DateTimeFormatterUtil.clinicZone).toOffsetDateTime().toString()
    private val futureEndClinic = futureStartUtc.plus(20, ChronoUnit.MINUTES).atZone(DateTimeFormatterUtil.clinicZone).toOffsetDateTime().toString()

    val openSlot = AvailableSlot(
        providerId = "prov-1",
        providerName = "Dr. Mekonnen",
        departmentId = "dept-1",
        facilityId = "fac-1",
        startAtClinic = futureStartClinic,
        endAtClinic = futureEndClinic,
        startAtUtc = futureStartUtc.toString(),
        slotDurationMinutes = 20,
    )

    var nextBookError: AppError? = null
    var nextRescheduleError: AppError? = null
    var bookCalls = 0
    var availabilityCalls = 0
    var allAppointments = mutableListOf(
        sampleAppointment("appt-1", AppointmentStatus.BOOKED),
        sampleAppointment("appt-2", AppointmentStatus.CONFIRMED),
        sampleAppointment("appt-3", AppointmentStatus.COMPLETED),
    )

    override suspend fun queryAvailability(
        dateIso: String,
        facilityId: String?,
        departmentId: String?,
        serviceId: String?,
        providerId: String?,
    ): AppResult<AvailabilityResult> {
        availabilityCalls++
        return AppResult.Success(
            AvailabilityResult(
                date = dateIso,
                timezone = "Africa/Addis_Ababa",
                emergencyNotice = null,
                slots = listOf(openSlot),
            ),
        )
    }

    override suspend fun bookAppointment(
        facilityId: String,
        departmentId: String,
        serviceId: String,
        providerId: String,
        scheduledAtIso: String,
        patientNotes: String?,
    ): AppResult<Appointment> {
        bookCalls++
        nextBookError?.let { return AppResult.Error(it) }
        return AppResult.Success(sampleAppointment("appt-new", AppointmentStatus.BOOKED, patientNotes))
    }

    override suspend fun getMyAppointments(
        skip: Int,
        limit: Int,
        status: AppointmentStatus?,
    ): AppResult<PagedAppointmentsResult> {
        val filtered = if (status == null) allAppointments else allAppointments.filter { it.status == status }
        val page = filtered.drop(skip).take(limit)
        return AppResult.Success(PagedAppointmentsResult(page, filtered.size, skip, limit))
    }

    override suspend fun getAppointmentDetails(appointmentId: String): AppResult<Appointment> {
        val found = allAppointments.firstOrNull { it.id == appointmentId }
            ?: return AppResult.Error(AppError.HttpError(404, "Appointment not found"))
        return AppResult.Success(found)
    }

    override suspend fun cancelAppointment(
        appointmentId: String,
        cancellationReason: String,
    ): AppResult<Appointment> {
        val cancelled = sampleAppointment(appointmentId, AppointmentStatus.CANCELLED)
            .copy(cancellationReason = cancellationReason)
        return AppResult.Success(cancelled)
    }

    override suspend fun rescheduleAppointment(
        appointmentId: String,
        providerId: String?,
        scheduledAtIso: String,
        reason: String?,
    ): AppResult<Appointment> {
        nextRescheduleError?.let { return AppResult.Error(it) }
        return AppResult.Success(
            sampleAppointment(appointmentId, AppointmentStatus.BOOKED)
                .copy(scheduledAtClinic = scheduledAtIso),
        )
    }

    fun sampleAppointment(
        id: String,
        status: AppointmentStatus,
        notes: String? = "Headache",
    ): Appointment = Appointment(
        id = id,
        referenceNumber = "GSQ-$id",
        patientId = "patient-1",
        patientName = "Abebe Bikila",
        facilityId = "fac-1",
        facilityName = "Gondar Poly Clinic",
        departmentId = "dept-1",
        departmentName = "Outpatient",
        serviceId = "svc-1",
        serviceName = "General Consultation",
        providerId = "prov-1",
        providerName = "Dr. Mekonnen",
        scheduledAtUtc = futureStartUtc.toString(),
        scheduledEndAtUtc = futureStartUtc.plus(20, ChronoUnit.MINUTES).toString(),
        scheduledAtClinic = futureStartClinic,
        patientNotes = notes,
        status = status,
        cancellationReason = null,
        cancelledAt = null,
        checkedInAt = null,
        completedAt = null,
        createdAt = "2026-12-01T08:00:00Z",
        updatedAt = "2026-12-01T08:00:00Z",
        auditLogs = listOf(
            AppointmentAuditLog("log-1", "BOOKED", null, status.name, "Initial booking", "2026-12-01T08:00:00Z"),
        ),
    )
}

class AppointmentViewModelsTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private fun buildBookViewModel(
        clinicRepo: ClinicRepository,
        apptRepo: AppointmentRepository,
        savedStateHandle: SavedStateHandle = SavedStateHandle(),
    ) = BookAppointmentViewModel(
        savedStateHandle = savedStateHandle,
        getFacilitiesUseCase = GetFacilitiesUseCase(clinicRepo),
        getDepartmentsUseCase = GetDepartmentsUseCase(clinicRepo),
        getServicesUseCase = GetServicesUseCase(clinicRepo),
        getServiceDetailsUseCase = GetServiceDetailsUseCase(clinicRepo),
        getDepartmentDetailsUseCase = GetDepartmentDetailsUseCase(clinicRepo),
        getFacilityDetailsUseCase = GetFacilityDetailsUseCase(clinicRepo),
        queryAvailabilityUseCase = QueryAvailabilityUseCase(apptRepo),
        bookAppointmentUseCase = BookAppointmentUseCase(apptRepo),
    )

    @Test
    fun `BookAppointmentViewModel resolves preselected service loads live slots and completes booking`() {
        val clinicRepo = FakeBookingClinicRepository()
        val apptRepo = FakeAppointmentRepository()

        val vm = buildBookViewModel(
            clinicRepo = clinicRepo,
            apptRepo = apptRepo,
            savedStateHandle = SavedStateHandle(mapOf(ScreenRoute.ARG_SERVICE_ID to "svc-1")),
        )

        val stateAfterInit = vm.uiState.value
        assertEquals("Gondar Poly Clinic", stateAfterInit.selectedFacility?.facilityName)
        assertEquals("Outpatient", stateAfterInit.selectedDepartment?.departmentName)
        assertEquals("General Consultation", stateAfterInit.selectedService?.serviceName)
        assertEquals(1, stateAfterInit.availableSlots.size)

        vm.selectSlot(apptRepo.openSlot)
        vm.updatePatientNotes("Follow up cough")
        assertTrue(vm.uiState.value.canSubmit)

        vm.submitBooking()
        assertNotNull(vm.uiState.value.bookedAppointment)
        assertEquals("GSQ-appt-new", vm.uiState.value.bookedAppointment?.referenceNumber)
        assertEquals(1, apptRepo.bookCalls)
    }

    @Test
    fun `BookAppointmentViewModel blocks EMERGENCY service booking and handles 409 slot conflicts`() {
        val clinicRepo = FakeBookingClinicRepository()
        val apptRepo = FakeAppointmentRepository()

        val vm = buildBookViewModel(clinicRepo = clinicRepo, apptRepo = apptRepo)
        vm.selectFacility(clinicRepo.facilities.first())
        vm.selectDepartment(clinicRepo.departments.first())
        vm.selectService(clinicRepo.emergencyService)

        assertTrue(vm.uiState.value.isEmergencyServiceSelected)
        assertFalse(vm.uiState.value.canSubmit)
        assertNotNull(vm.uiState.value.emergencyNotice)

        vm.submitBooking()
        assertEquals(0, apptRepo.bookCalls)

        // Switch to outpatient, pick slot, simulate 409 conflict triggering slot refresh
        vm.selectService(clinicRepo.opdService)
        val availabilityBefore = apptRepo.availabilityCalls
        apptRepo.nextBookError = AppError.HttpError(409, "Slot already taken")
        vm.selectSlot(apptRepo.openSlot)
        vm.submitBooking()

        assertNull(vm.uiState.value.bookedAppointment)
        assertEquals("Slot already taken", vm.uiState.value.errorMessage)
        assertTrue(apptRepo.availabilityCalls > availabilityBefore)
    }

    @Test
    fun `MyAppointmentsViewModel loads list filters by status and paginates`() {
        val repo = FakeAppointmentRepository()
        val vm = MyAppointmentsViewModel(GetMyAppointmentsUseCase(repo))

        assertEquals(3, vm.uiState.value.appointments.size)
        vm.selectStatusFilter(AppointmentStatus.CONFIRMED)
        assertEquals(1, vm.uiState.value.appointments.size)
        assertEquals(AppointmentStatus.CONFIRMED, vm.uiState.value.appointments.first().status)

        // Verify silent refresh picks up status changes after returning from detail/booking screen
        repo.allAppointments[1] = repo.sampleAppointment("appt-2", AppointmentStatus.CANCELLED)
        vm.refreshSilently()
        assertEquals(0, vm.uiState.value.appointments.size)
    }

    @Test
    fun `AppointmentDetailViewModel enforces cancel reason rules reschedule flow and status guards`() {
        val repo = FakeAppointmentRepository()
        val vm = AppointmentDetailViewModel(
            savedStateHandle = SavedStateHandle(mapOf(ScreenRoute.ARG_APPOINTMENT_ID to "appt-1")),
            getAppointmentDetailsUseCase = GetAppointmentDetailsUseCase(repo),
            cancelAppointmentUseCase = CancelAppointmentUseCase(repo),
            queryAvailabilityUseCase = QueryAvailabilityUseCase(repo),
            rescheduleAppointmentUseCase = RescheduleAppointmentUseCase(repo),
        )

        assertNotNull(vm.uiState.value.appointment)
        assertTrue(vm.uiState.value.appointment!!.canCancel)

        // Test reschedule
        vm.openRescheduleDialog()
        assertTrue(vm.uiState.value.showRescheduleDialog)
        assertEquals(1, vm.uiState.value.rescheduleSlots.size)
        vm.selectRescheduleSlot(repo.openSlot)
        vm.submitReschedule()
        assertFalse(vm.uiState.value.showRescheduleDialog)
        assertNotNull(vm.uiState.value.actionBannerMessage)

        // Test cancel validation (< 3 chars)
        vm.openCancelDialog()
        vm.updateCancelReason("no")
        vm.submitCancel()
        assertNotNull(vm.uiState.value.cancelErrorMessage)
        assertTrue(vm.uiState.value.showCancelDialog)

        // Valid cancellation updates status to CANCELLED and locks further actions
        vm.updateCancelReason("Travel delayed until next week")
        vm.submitCancel()
        assertFalse(vm.uiState.value.showCancelDialog)
        assertEquals(AppointmentStatus.CANCELLED, vm.uiState.value.appointment?.status)
        assertFalse(vm.uiState.value.appointment!!.canCancel)
        assertFalse(vm.uiState.value.appointment!!.canReschedule)
    }
}
