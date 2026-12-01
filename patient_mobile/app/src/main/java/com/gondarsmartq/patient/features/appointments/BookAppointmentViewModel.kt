package com.gondarsmartq.patient.features.appointments

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.common.DateTimeFormatterUtil
import com.gondarsmartq.patient.core.navigation.ScreenRoute
import com.gondarsmartq.patient.data.models.ServiceType
import com.gondarsmartq.patient.domain.models.Appointment
import com.gondarsmartq.patient.domain.models.AvailableSlot
import com.gondarsmartq.patient.domain.models.Department
import com.gondarsmartq.patient.domain.models.Facility
import com.gondarsmartq.patient.domain.models.MedicalService
import com.gondarsmartq.patient.domain.usecases.BookAppointmentUseCase
import com.gondarsmartq.patient.domain.usecases.GetDepartmentDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetDepartmentsUseCase
import com.gondarsmartq.patient.domain.usecases.GetFacilitiesUseCase
import com.gondarsmartq.patient.domain.usecases.GetFacilityDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetServiceDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetServicesUseCase
import com.gondarsmartq.patient.domain.usecases.QueryAvailabilityUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.LocalDate
import javax.inject.Inject

data class BookAppointmentUiState(
    val isInitialLoading: Boolean = true,
    val facilities: List<Facility> = emptyList(),
    val selectedFacility: Facility? = null,
    val isDepartmentsLoading: Boolean = false,
    val departments: List<Department> = emptyList(),
    val selectedDepartment: Department? = null,
    val isServicesLoading: Boolean = false,
    val services: List<MedicalService> = emptyList(),
    val selectedService: MedicalService? = null,
    val selectedDate: LocalDate = DateTimeFormatterUtil.clinicTodayDate(),
    val isSlotsLoading: Boolean = false,
    val availableSlots: List<AvailableSlot> = emptyList(),
    val emergencyNotice: String? = null,
    val selectedProviderFilterId: String? = null,
    val selectedSlot: AvailableSlot? = null,
    val patientNotes: String = "",
    val isSubmitting: Boolean = false,
    val errorMessage: String? = null,
    val slotErrorMessage: String? = null,
    val bookedAppointment: Appointment? = null,
) {
    val isEmergencyServiceSelected: Boolean
        get() = selectedService?.serviceType == ServiceType.EMERGENCY

    val canSubmit: Boolean
        get() = !isSubmitting &&
            selectedFacility != null &&
            selectedDepartment != null &&
            selectedService != null &&
            !isEmergencyServiceSelected &&
            selectedSlot != null &&
            patientNotes.trim().length <= 500
}

@HiltViewModel
class BookAppointmentViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val getFacilitiesUseCase: GetFacilitiesUseCase,
    private val getDepartmentsUseCase: GetDepartmentsUseCase,
    private val getServicesUseCase: GetServicesUseCase,
    private val getServiceDetailsUseCase: GetServiceDetailsUseCase,
    private val getDepartmentDetailsUseCase: GetDepartmentDetailsUseCase,
    private val getFacilityDetailsUseCase: GetFacilityDetailsUseCase,
    private val queryAvailabilityUseCase: QueryAvailabilityUseCase,
    private val bookAppointmentUseCase: BookAppointmentUseCase,
) : ViewModel() {

    private val initialFacilityId: String? = savedStateHandle[ScreenRoute.ARG_FACILITY_ID]
    private val initialDepartmentId: String? = savedStateHandle[ScreenRoute.ARG_DEPARTMENT_ID]
    private val initialServiceId: String? = savedStateHandle[ScreenRoute.ARG_SERVICE_ID]

    private val _uiState = MutableStateFlow(BookAppointmentUiState())
    val uiState: StateFlow<BookAppointmentUiState> = _uiState.asStateFlow()

    init {
        initializeSelection()
    }

    fun initializeSelection() {
        viewModelScope.launch {
            _uiState.update { it.copy(isInitialLoading = true, errorMessage = null) }

            val facilitiesResult = getFacilitiesUseCase(skip = 0, limit = 100)
            val loadedFacilities = when (facilitiesResult) {
                is AppResult.Success -> facilitiesResult.data.items.filter { it.isActive }
                is AppResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isInitialLoading = false,
                            errorMessage = facilitiesResult.error.userMessage,
                        )
                    }
                    return@launch
                }
            }

            // If opened directly from a specific service, resolve the full Facility -> Department -> Service chain
            if (!initialServiceId.isNullOrBlank()) {
                val serviceRes = getServiceDetailsUseCase(initialServiceId)
                if (serviceRes is AppResult.Success) {
                    val preService = serviceRes.data.item
                    val deptRes = getDepartmentDetailsUseCase(preService.departmentId)
                    val preDepartment = (deptRes as? AppResult.Success)?.data?.item
                    val targetFacilityId = preDepartment?.facilityId ?: initialFacilityId
                    val preFacility = loadedFacilities.firstOrNull { it.id == targetFacilityId }
                        ?: targetFacilityId?.let { (getFacilityDetailsUseCase(it) as? AppResult.Success)?.data?.item }

                    if (preFacility != null && preDepartment != null) {
                        val depts = loadDepartmentsList(preFacility.id)
                        val services = loadServicesList(preFacility.id, preDepartment.id)
                        _uiState.update {
                            it.copy(
                                isInitialLoading = false,
                                facilities = if (loadedFacilities.any { f -> f.id == preFacility.id }) loadedFacilities else loadedFacilities + preFacility,
                                selectedFacility = preFacility,
                                departments = depts.ifEmpty { listOf(preDepartment) },
                                selectedDepartment = preDepartment,
                                services = services.ifEmpty { listOf(preService) },
                                selectedService = preService,
                                selectedSlot = null,
                                selectedProviderFilterId = null,
                            )
                        }
                        refreshAvailability()
                        return@launch
                    }
                }
            }

            val preselectedFacility = initialFacilityId?.let { id ->
                loadedFacilities.firstOrNull { it.id == id }
                    ?: (getFacilityDetailsUseCase(id) as? AppResult.Success)?.data?.item
            }

            if (preselectedFacility != null) {
                val depts = loadDepartmentsList(preselectedFacility.id)
                val preselectedDept = initialDepartmentId?.let { dId -> depts.firstOrNull { it.id == dId } }
                val services = if (preselectedDept != null) {
                    loadServicesList(preselectedFacility.id, preselectedDept.id)
                } else {
                    emptyList()
                }
                _uiState.update {
                    it.copy(
                        isInitialLoading = false,
                        facilities = loadedFacilities,
                        selectedFacility = preselectedFacility,
                        departments = depts,
                        selectedDepartment = preselectedDept,
                        services = services,
                    )
                }
            } else {
                _uiState.update {
                    it.copy(
                        isInitialLoading = false,
                        facilities = loadedFacilities,
                    )
                }
            }
        }
    }

    fun selectFacility(facility: Facility) {
        if (_uiState.value.selectedFacility?.id == facility.id) return
        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    selectedFacility = facility,
                    isDepartmentsLoading = true,
                    departments = emptyList(),
                    selectedDepartment = null,
                    services = emptyList(),
                    selectedService = null,
                    availableSlots = emptyList(),
                    emergencyNotice = null,
                    selectedSlot = null,
                    selectedProviderFilterId = null,
                    errorMessage = null,
                    slotErrorMessage = null,
                )
            }
            when (val result = getDepartmentsUseCase(facilityId = facility.id, skip = 0, limit = 100)) {
                is AppResult.Success -> {
                    _uiState.update {
                        it.copy(
                            isDepartmentsLoading = false,
                            departments = result.data.items.filter { d -> d.isActive },
                        )
                    }
                }
                is AppResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isDepartmentsLoading = false,
                            errorMessage = result.error.userMessage,
                        )
                    }
                }
            }
        }
    }

    fun selectDepartment(department: Department) {
        if (_uiState.value.selectedDepartment?.id == department.id) return
        val facilityId = _uiState.value.selectedFacility?.id ?: department.facilityId
        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    selectedDepartment = department,
                    isServicesLoading = true,
                    services = emptyList(),
                    selectedService = null,
                    availableSlots = emptyList(),
                    emergencyNotice = null,
                    selectedSlot = null,
                    selectedProviderFilterId = null,
                    errorMessage = null,
                    slotErrorMessage = null,
                )
            }
            when (
                val result = getServicesUseCase(
                    facilityId = facilityId,
                    departmentId = department.id,
                    skip = 0,
                    limit = 100,
                )
            ) {
                is AppResult.Success -> {
                    _uiState.update {
                        it.copy(
                            isServicesLoading = false,
                            services = result.data.items.filter { s -> s.isActive },
                        )
                    }
                }
                is AppResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isServicesLoading = false,
                            errorMessage = result.error.userMessage,
                        )
                    }
                }
            }
        }
    }

    fun selectService(service: MedicalService) {
        _uiState.update {
            it.copy(
                selectedService = service,
                selectedSlot = null,
                selectedProviderFilterId = null,
                availableSlots = emptyList(),
                emergencyNotice = if (service.serviceType == ServiceType.EMERGENCY) {
                    "Emergency services require immediate in-person triage and cannot be scheduled as future appointments."
                } else {
                    null
                },
                errorMessage = null,
                slotErrorMessage = null,
            )
        }
        refreshAvailability()
    }

    fun selectDate(date: LocalDate) {
        if (DateTimeFormatterUtil.isPastClinicDate(date)) {
            _uiState.update {
                it.copy(slotErrorMessage = "Cannot select a past date in Ethiopia/Addis Ababa clinic time.")
            }
            return
        }
        _uiState.update {
            it.copy(
                selectedDate = date,
                selectedSlot = null,
                selectedProviderFilterId = null,
                slotErrorMessage = null,
            )
        }
        refreshAvailability()
    }

    fun selectProviderFilter(providerId: String?) {
        _uiState.update { state ->
            val currentSlotStillVisible = providerId == null || state.selectedSlot?.providerId == providerId
            state.copy(
                selectedProviderFilterId = providerId,
                selectedSlot = if (currentSlotStillVisible) state.selectedSlot else null,
            )
        }
    }

    fun selectSlot(slot: AvailableSlot) {
        _uiState.update {
            it.copy(selectedSlot = slot, errorMessage = null)
        }
    }

    fun updatePatientNotes(notes: String) {
        if (notes.length <= 500) {
            _uiState.update { it.copy(patientNotes = notes, errorMessage = null) }
        }
    }

    fun refreshAvailability() {
        val current = _uiState.value
        val facility = current.selectedFacility ?: return
        val department = current.selectedDepartment ?: return
        val service = current.selectedService ?: return

        if (DateTimeFormatterUtil.isPastClinicDate(current.selectedDate)) {
            _uiState.update {
                it.copy(
                    availableSlots = emptyList(),
                    slotErrorMessage = "Cannot query availability for a past clinic date.",
                )
            }
            return
        }

        if (service.serviceType == ServiceType.EMERGENCY) {
            _uiState.update {
                it.copy(
                    isSlotsLoading = false,
                    availableSlots = emptyList(),
                    selectedSlot = null,
                    emergencyNotice = "Emergency services require immediate in-person triage and cannot be booked online.",
                )
            }
            return
        }

        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    isSlotsLoading = true,
                    slotErrorMessage = null,
                    selectedSlot = null,
                )
            }
            when (
                val result = queryAvailabilityUseCase(
                    dateIso = current.selectedDate.toString(),
                    facilityId = facility.id,
                    departmentId = department.id,
                    serviceId = service.id,
                )
            ) {
                is AppResult.Success -> {
                    val futureSlots = result.data.slots.filter { slot ->
                        DateTimeFormatterUtil.isSlotInFuture(slot.startAtUtc)
                    }
                    _uiState.update {
                        it.copy(
                            isSlotsLoading = false,
                            availableSlots = futureSlots,
                            emergencyNotice = result.data.emergencyNotice,
                            slotErrorMessage = null,
                        )
                    }
                }
                is AppResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isSlotsLoading = false,
                            availableSlots = emptyList(),
                            slotErrorMessage = result.error.userMessage,
                        )
                    }
                }
            }
        }
    }

    fun submitBooking() {
        val current = _uiState.value
        if (current.isSubmitting) return
        val facility = current.selectedFacility
        val department = current.selectedDepartment
        val service = current.selectedService
        val slot = current.selectedSlot

        if (facility == null || department == null || service == null) {
            _uiState.update { it.copy(errorMessage = "Please select a facility, department, and service.") }
            return
        }
        if (service.serviceType == ServiceType.EMERGENCY) {
            _uiState.update {
                it.copy(errorMessage = "Emergency services cannot be scheduled online. Proceed directly to Emergency triage.")
            }
            return
        }
        if (slot == null) {
            _uiState.update { it.copy(errorMessage = "Please select an open time slot.") }
            return
        }
        if (!DateTimeFormatterUtil.isSlotInFuture(slot.startAtUtc)) {
            _uiState.update {
                it.copy(
                    selectedSlot = null,
                    errorMessage = "That time slot has already passed. Refreshing open slots.",
                )
            }
            refreshAvailability()
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isSubmitting = true, errorMessage = null) }
            when (
                val result = bookAppointmentUseCase(
                    facilityId = facility.id,
                    departmentId = department.id,
                    serviceId = service.id,
                    providerId = slot.providerId,
                    scheduledAtIso = slot.startAtClinic,
                    patientNotes = current.patientNotes,
                )
            ) {
                is AppResult.Success -> {
                    _uiState.update {
                        it.copy(
                            isSubmitting = false,
                            bookedAppointment = result.data,
                            errorMessage = null,
                        )
                    }
                }
                is AppResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isSubmitting = false,
                            errorMessage = result.error.userMessage,
                        )
                    }
                    // Refresh live availability if slot conflict (409) or bad request (400) occurred
                    if (result.error is com.gondarsmartq.patient.core.common.AppError.HttpError &&
                        result.error.statusCode in listOf(400, 409)
                    ) {
                        refreshAvailability()
                    }
                }
            }
        }
    }

    fun startAnotherBooking() {
        _uiState.update {
            it.copy(
                bookedAppointment = null,
                selectedSlot = null,
                patientNotes = "",
                errorMessage = null,
            )
        }
        refreshAvailability()
    }

    private suspend fun loadDepartmentsList(facilityId: String): List<Department> {
        return when (val res = getDepartmentsUseCase(facilityId = facilityId, skip = 0, limit = 100)) {
            is AppResult.Success -> res.data.items.filter { it.isActive }
            is AppResult.Error -> emptyList()
        }
    }

    private suspend fun loadServicesList(facilityId: String, departmentId: String): List<MedicalService> {
        return when (
            val res = getServicesUseCase(
                facilityId = facilityId,
                departmentId = departmentId,
                skip = 0,
                limit = 100,
            )
        ) {
            is AppResult.Success -> res.data.items.filter { it.isActive }
            is AppResult.Error -> emptyList()
        }
    }
}
