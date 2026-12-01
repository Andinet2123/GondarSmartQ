package com.gondarsmartq.patient.features.appointments

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gondarsmartq.patient.core.common.AppError
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.common.DateTimeFormatterUtil
import com.gondarsmartq.patient.core.navigation.ScreenRoute
import com.gondarsmartq.patient.domain.models.Appointment
import com.gondarsmartq.patient.domain.models.AvailableSlot
import com.gondarsmartq.patient.domain.usecases.CancelAppointmentUseCase
import com.gondarsmartq.patient.domain.usecases.GetAppointmentDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.QueryAvailabilityUseCase
import com.gondarsmartq.patient.domain.usecases.RescheduleAppointmentUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.LocalDate
import javax.inject.Inject

data class AppointmentDetailUiState(
    val isLoading: Boolean = true,
    val appointment: Appointment? = null,
    val errorMessage: String? = null,
    val actionBannerMessage: String? = null,
    // Cancel dialog state
    val showCancelDialog: Boolean = false,
    val cancelReason: String = "",
    val isCancelling: Boolean = false,
    val cancelErrorMessage: String? = null,
    // Reschedule dialog state
    val showRescheduleDialog: Boolean = false,
    val rescheduleDate: LocalDate = DateTimeFormatterUtil.clinicTodayDate(),
    val isRescheduleSlotsLoading: Boolean = false,
    val rescheduleSlots: List<AvailableSlot> = emptyList(),
    val selectedRescheduleProviderId: String? = null,
    val selectedRescheduleSlot: AvailableSlot? = null,
    val rescheduleReason: String = "",
    val isRescheduling: Boolean = false,
    val rescheduleErrorMessage: String? = null,
)

@HiltViewModel
class AppointmentDetailViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val getAppointmentDetailsUseCase: GetAppointmentDetailsUseCase,
    private val cancelAppointmentUseCase: CancelAppointmentUseCase,
    private val queryAvailabilityUseCase: QueryAvailabilityUseCase,
    private val rescheduleAppointmentUseCase: RescheduleAppointmentUseCase,
) : ViewModel() {

    private val appointmentId: String = checkNotNull(savedStateHandle[ScreenRoute.ARG_APPOINTMENT_ID]) {
        "appointmentId navigation argument is required"
    }

    private val _uiState = MutableStateFlow(AppointmentDetailUiState())
    val uiState: StateFlow<AppointmentDetailUiState> = _uiState.asStateFlow()

    init {
        loadAppointment()
    }

    fun loadAppointment() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            when (val result = getAppointmentDetailsUseCase(appointmentId)) {
                is AppResult.Success -> {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            appointment = result.data,
                            errorMessage = null,
                        )
                    }
                }
                is AppResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = result.error.userMessage,
                        )
                    }
                }
            }
        }
    }

    fun openCancelDialog() {
        val appointment = _uiState.value.appointment ?: return
        if (!appointment.canCancel) return
        _uiState.update {
            it.copy(
                showCancelDialog = true,
                cancelReason = "",
                cancelErrorMessage = null,
            )
        }
    }

    fun dismissCancelDialog() {
        if (_uiState.value.isCancelling) return
        _uiState.update { it.copy(showCancelDialog = false, cancelErrorMessage = null) }
    }

    fun updateCancelReason(reason: String) {
        if (reason.length <= 500) {
            _uiState.update { it.copy(cancelReason = reason, cancelErrorMessage = null) }
        }
    }

    fun submitCancel() {
        val current = _uiState.value
        if (current.isCancelling) return
        val appointment = current.appointment ?: return
        if (!appointment.canCancel) {
            _uiState.update {
                it.copy(
                    showCancelDialog = false,
                    actionBannerMessage = "Only booked or confirmed appointments can be cancelled.",
                )
            }
            return
        }
        val trimmed = current.cancelReason.trim()
        if (trimmed.length < 3 || trimmed.length > 500) {
            _uiState.update {
                it.copy(cancelErrorMessage = "Cancellation reason must be between 3 and 500 characters.")
            }
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isCancelling = true, cancelErrorMessage = null) }
            when (val result = cancelAppointmentUseCase(appointment.id, trimmed)) {
                is AppResult.Success -> {
                    _uiState.update {
                        it.copy(
                            isCancelling = false,
                            showCancelDialog = false,
                            appointment = result.data,
                            cancelReason = "",
                            actionBannerMessage = "Appointment ${result.data.referenceNumber} was cancelled.",
                        )
                    }
                }
                is AppResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isCancelling = false,
                            cancelErrorMessage = result.error.userMessage,
                        )
                    }
                }
            }
        }
    }

    fun openRescheduleDialog() {
        val appointment = _uiState.value.appointment ?: return
        if (!appointment.canReschedule) return
        val today = DateTimeFormatterUtil.clinicTodayDate()
        val parsedAppointmentDate = DateTimeFormatterUtil.parseToInstant(appointment.scheduledAtClinic)
            ?.atZone(DateTimeFormatterUtil.clinicZone)
            ?.toLocalDate()
        val initialDate = if (parsedAppointmentDate != null && !DateTimeFormatterUtil.isPastClinicDate(parsedAppointmentDate, today)) {
            parsedAppointmentDate
        } else {
            today
        }
        _uiState.update {
            it.copy(
                showRescheduleDialog = true,
                rescheduleDate = initialDate,
                rescheduleSlots = emptyList(),
                selectedRescheduleProviderId = null,
                selectedRescheduleSlot = null,
                rescheduleReason = "",
                rescheduleErrorMessage = null,
            )
        }
        loadRescheduleAvailability()
    }

    fun dismissRescheduleDialog() {
        if (_uiState.value.isRescheduling) return
        _uiState.update { it.copy(showRescheduleDialog = false, rescheduleErrorMessage = null) }
    }

    fun selectRescheduleDate(date: LocalDate) {
        if (DateTimeFormatterUtil.isPastClinicDate(date)) {
            _uiState.update {
                it.copy(rescheduleErrorMessage = "Cannot reschedule to a past clinic date.")
            }
            return
        }
        _uiState.update {
            it.copy(
                rescheduleDate = date,
                selectedRescheduleSlot = null,
                selectedRescheduleProviderId = null,
                rescheduleErrorMessage = null,
            )
        }
        loadRescheduleAvailability()
    }

    fun selectRescheduleProviderFilter(providerId: String?) {
        _uiState.update { state ->
            val keepSlot = providerId == null || state.selectedRescheduleSlot?.providerId == providerId
            state.copy(
                selectedRescheduleProviderId = providerId,
                selectedRescheduleSlot = if (keepSlot) state.selectedRescheduleSlot else null,
            )
        }
    }

    fun selectRescheduleSlot(slot: AvailableSlot) {
        _uiState.update {
            it.copy(selectedRescheduleSlot = slot, rescheduleErrorMessage = null)
        }
    }

    fun updateRescheduleReason(reason: String) {
        if (reason.length <= 500) {
            _uiState.update { it.copy(rescheduleReason = reason, rescheduleErrorMessage = null) }
        }
    }

    fun loadRescheduleAvailability() {
        val current = _uiState.value
        val appointment = current.appointment ?: return
        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    isRescheduleSlotsLoading = true,
                    rescheduleErrorMessage = null,
                    selectedRescheduleSlot = null,
                )
            }
            when (
                val result = queryAvailabilityUseCase(
                    dateIso = current.rescheduleDate.toString(),
                    facilityId = appointment.facilityId,
                    departmentId = appointment.departmentId,
                    serviceId = appointment.serviceId,
                )
            ) {
                is AppResult.Success -> {
                    val openFutureSlots = result.data.slots.filter { slot ->
                        DateTimeFormatterUtil.isSlotInFuture(slot.startAtUtc)
                    }
                    _uiState.update {
                        it.copy(
                            isRescheduleSlotsLoading = false,
                            rescheduleSlots = openFutureSlots,
                            rescheduleErrorMessage = result.data.emergencyNotice,
                        )
                    }
                }
                is AppResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isRescheduleSlotsLoading = false,
                            rescheduleSlots = emptyList(),
                            rescheduleErrorMessage = result.error.userMessage,
                        )
                    }
                }
            }
        }
    }

    fun submitReschedule() {
        val current = _uiState.value
        if (current.isRescheduling) return
        val appointment = current.appointment ?: return
        if (!appointment.canReschedule) {
            _uiState.update {
                it.copy(
                    showRescheduleDialog = false,
                    actionBannerMessage = "Only booked or confirmed appointments can be rescheduled.",
                )
            }
            return
        }
        val slot = current.selectedRescheduleSlot
        if (slot == null) {
            _uiState.update { it.copy(rescheduleErrorMessage = "Please pick a new available time slot.") }
            return
        }
        if (!DateTimeFormatterUtil.isSlotInFuture(slot.startAtUtc)) {
            _uiState.update {
                it.copy(
                    selectedRescheduleSlot = null,
                    rescheduleErrorMessage = "Selected slot has already passed. Refreshing slots.",
                )
            }
            loadRescheduleAvailability()
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isRescheduling = true, rescheduleErrorMessage = null) }
            when (
                val result = rescheduleAppointmentUseCase(
                    appointmentId = appointment.id,
                    providerId = slot.providerId,
                    scheduledAtIso = slot.startAtClinic,
                    reason = current.rescheduleReason,
                )
            ) {
                is AppResult.Success -> {
                    _uiState.update {
                        it.copy(
                            isRescheduling = false,
                            showRescheduleDialog = false,
                            appointment = result.data,
                            rescheduleReason = "",
                            actionBannerMessage = "Appointment rescheduled to ${DateTimeFormatterUtil.formatInstantToClinicTime(result.data.scheduledAtClinic)}.",
                        )
                    }
                }
                is AppResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isRescheduling = false,
                            rescheduleErrorMessage = result.error.userMessage,
                        )
                    }
                    if (result.error is AppError.HttpError && result.error.statusCode in listOf(400, 409)) {
                        loadRescheduleAvailability()
                    }
                }
            }
        }
    }
}
