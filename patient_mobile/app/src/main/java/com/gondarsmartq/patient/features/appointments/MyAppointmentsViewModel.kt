package com.gondarsmartq.patient.features.appointments

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.data.models.AppointmentStatus
import com.gondarsmartq.patient.domain.models.Appointment
import com.gondarsmartq.patient.domain.usecases.GetMyAppointmentsUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class MyAppointmentsUiState(
    val isLoading: Boolean = true,
    val isRefreshing: Boolean = false,
    val isLoadingMore: Boolean = false,
    val selectedStatus: AppointmentStatus? = null,
    val appointments: List<Appointment> = emptyList(),
    val total: Int = 0,
    val errorMessage: String? = null,
) {
    val hasMore: Boolean
        get() = appointments.size < total
}

@HiltViewModel
class MyAppointmentsViewModel @Inject constructor(
    private val getMyAppointmentsUseCase: GetMyAppointmentsUseCase,
) : ViewModel() {

    private val pageSize = 20

    private val _uiState = MutableStateFlow(MyAppointmentsUiState())
    val uiState: StateFlow<MyAppointmentsUiState> = _uiState.asStateFlow()

    init {
        loadAppointments(isRefresh = false)
    }

    fun selectStatusFilter(status: AppointmentStatus?) {
        if (_uiState.value.selectedStatus == status) return
        _uiState.update {
            it.copy(
                selectedStatus = status,
                appointments = emptyList(),
                total = 0,
                errorMessage = null,
            )
        }
        loadAppointments(isRefresh = false)
    }

    fun refresh() {
        loadAppointments(isRefresh = true)
    }

    fun refreshSilently() {
        if (_uiState.value.isLoading || _uiState.value.isRefreshing) return
        loadAppointments(isRefresh = false)
    }

    fun loadAppointments(isRefresh: Boolean = false) {
        val status = _uiState.value.selectedStatus
        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    isLoading = !isRefresh && it.appointments.isEmpty(),
                    isRefreshing = isRefresh,
                    errorMessage = null,
                )
            }
            when (
                val result = getMyAppointmentsUseCase(
                    skip = 0,
                    limit = pageSize,
                    status = status,
                )
            ) {
                is AppResult.Success -> {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            isRefreshing = false,
                            appointments = result.data.items,
                            total = result.data.total,
                            errorMessage = null,
                        )
                    }
                }
                is AppResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            isRefreshing = false,
                            errorMessage = result.error.userMessage,
                        )
                    }
                }
            }
        }
    }

    fun loadMore() {
        val current = _uiState.value
        if (current.isLoading || current.isRefreshing || current.isLoadingMore || !current.hasMore) {
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isLoadingMore = true, errorMessage = null) }
            when (
                val result = getMyAppointmentsUseCase(
                    skip = current.appointments.size,
                    limit = pageSize,
                    status = current.selectedStatus,
                )
            ) {
                is AppResult.Success -> {
                    val combined = (current.appointments + result.data.items).distinctBy { it.id }
                    _uiState.update {
                        it.copy(
                            isLoadingMore = false,
                            appointments = combined,
                            total = result.data.total,
                        )
                    }
                }
                is AppResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isLoadingMore = false,
                            errorMessage = result.error.userMessage,
                        )
                    }
                }
            }
        }
    }
}
