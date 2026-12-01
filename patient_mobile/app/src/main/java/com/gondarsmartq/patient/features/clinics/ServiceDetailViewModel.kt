package com.gondarsmartq.patient.features.clinics

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.navigation.ScreenRoute
import com.gondarsmartq.patient.domain.models.Department
import com.gondarsmartq.patient.domain.models.Facility
import com.gondarsmartq.patient.domain.models.MedicalService
import com.gondarsmartq.patient.domain.usecases.GetDepartmentDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetFacilityDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetServiceDetailsUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class ServiceDetailUiState(
    val service: MedicalService? = null,
    val department: Department? = null,
    val facility: Facility? = null,
    val isLoading: Boolean = true,
    val isFromCache: Boolean = false,
    val cachedAtEpochMs: Long? = null,
    val errorMessage: String? = null,
)

@HiltViewModel
class ServiceDetailViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val getServiceDetails: GetServiceDetailsUseCase,
    private val getDepartmentDetails: GetDepartmentDetailsUseCase,
    private val getFacilityDetails: GetFacilityDetailsUseCase,
) : ViewModel() {

    private val serviceId: String = checkNotNull(savedStateHandle[ScreenRoute.ARG_SERVICE_ID])

    private val _uiState = MutableStateFlow(ServiceDetailUiState())
    val uiState: StateFlow<ServiceDetailUiState> = _uiState.asStateFlow()

    init {
        loadDetails()
    }

    fun loadDetails() {
        _uiState.update { it.copy(isLoading = true, errorMessage = null) }
        viewModelScope.launch {
            when (val svcRes = getServiceDetails(serviceId)) {
                is AppResult.Success -> {
                    val service = svcRes.data.item
                    val deptRes = getDepartmentDetails(service.departmentId)
                    val department = (deptRes as? AppResult.Success)?.data?.item
                    val facRes = department?.let { getFacilityDetails(it.facilityId) }
                    val facility = (facRes as? AppResult.Success)?.data?.item

                    val isCached = svcRes.data.isFromCache ||
                        ((deptRes as? AppResult.Success)?.data?.isFromCache == true) ||
                        ((facRes as? AppResult.Success)?.data?.isFromCache == true)
                    val cacheTime = svcRes.data.cachedAtEpochMs
                        ?: (deptRes as? AppResult.Success)?.data?.cachedAtEpochMs
                        ?: (facRes as? AppResult.Success)?.data?.cachedAtEpochMs

                    _uiState.update {
                        it.copy(
                            service = service,
                            department = department,
                            facility = facility,
                            isLoading = false,
                            isFromCache = isCached,
                            cachedAtEpochMs = cacheTime,
                            errorMessage = null,
                        )
                    }
                }
                is AppResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = svcRes.error.userMessage,
                        )
                    }
                }
            }
        }
    }
}
