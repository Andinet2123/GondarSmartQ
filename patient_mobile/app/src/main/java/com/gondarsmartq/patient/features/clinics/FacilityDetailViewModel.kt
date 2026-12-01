package com.gondarsmartq.patient.features.clinics

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.navigation.ScreenRoute
import com.gondarsmartq.patient.domain.models.Department
import com.gondarsmartq.patient.domain.models.Facility
import com.gondarsmartq.patient.domain.models.MedicalService
import com.gondarsmartq.patient.domain.usecases.GetDepartmentsUseCase
import com.gondarsmartq.patient.domain.usecases.GetFacilityDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetServicesUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class FacilityDetailUiState(
    val facility: Facility? = null,
    val departments: List<Department> = emptyList(),
    val departmentTotal: Int = 0,
    val servicesPreview: List<MedicalService> = emptyList(),
    val serviceTotal: Int = 0,
    val isLoading: Boolean = true,
    val isFromCache: Boolean = false,
    val cachedAtEpochMs: Long? = null,
    val errorMessage: String? = null,
)

@HiltViewModel
class FacilityDetailViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val getFacilityDetails: GetFacilityDetailsUseCase,
    private val getDepartments: GetDepartmentsUseCase,
    private val getServices: GetServicesUseCase,
) : ViewModel() {

    val facilityId: String = checkNotNull(savedStateHandle[ScreenRoute.ARG_FACILITY_ID])

    private val _uiState = MutableStateFlow(FacilityDetailUiState())
    val uiState: StateFlow<FacilityDetailUiState> = _uiState.asStateFlow()

    init {
        loadDetails()
    }

    fun loadDetails() {
        _uiState.update { it.copy(isLoading = true, errorMessage = null) }
        viewModelScope.launch {
            val facDeferred = async { getFacilityDetails(facilityId) }
            val deptDeferred = async { getDepartments(facilityId = facilityId, skip = 0, limit = 50) }
            val svcDeferred = async { getServices(facilityId = facilityId, skip = 0, limit = 20) }

            val facResult = facDeferred.await()
            val deptResult = deptDeferred.await()
            val svcResult = svcDeferred.await()

            when (facResult) {
                is AppResult.Success -> {
                    val depts = (deptResult as? AppResult.Success)?.data
                    val svcs = (svcResult as? AppResult.Success)?.data
                    val fromCache = facResult.data.isFromCache ||
                        (depts?.isFromCache == true) ||
                        (svcs?.isFromCache == true)
                    val cacheTime = facResult.data.cachedAtEpochMs
                        ?: depts?.cachedAtEpochMs
                        ?: svcs?.cachedAtEpochMs

                    _uiState.update {
                        it.copy(
                            facility = facResult.data.item,
                            departments = depts?.items.orEmpty(),
                            departmentTotal = depts?.total ?: 0,
                            servicesPreview = svcs?.items.orEmpty(),
                            serviceTotal = svcs?.total ?: 0,
                            isLoading = false,
                            isFromCache = fromCache,
                            cachedAtEpochMs = cacheTime,
                            errorMessage = null,
                        )
                    }
                }
                is AppResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = facResult.error.userMessage,
                        )
                    }
                }
            }
        }
    }
}
