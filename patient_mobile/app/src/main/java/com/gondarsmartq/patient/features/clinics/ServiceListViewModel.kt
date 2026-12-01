package com.gondarsmartq.patient.features.clinics

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.navigation.ScreenRoute
import com.gondarsmartq.patient.data.models.ServiceType
import com.gondarsmartq.patient.domain.models.MedicalService
import com.gondarsmartq.patient.domain.usecases.GetDepartmentDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetFacilityDetailsUseCase
import com.gondarsmartq.patient.domain.usecases.GetServicesUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class ServiceListUiState(
    val headerContextTitle: String? = null,
    val services: List<MedicalService> = emptyList(),
    val total: Int = 0,
    val searchQuery: String = "",
    val selectedServiceType: ServiceType? = null,
    val isLoading: Boolean = true,
    val isRefreshing: Boolean = false,
    val isLoadingMore: Boolean = false,
    val isFromCache: Boolean = false,
    val cachedAtEpochMs: Long? = null,
    val errorMessage: String? = null,
)

@OptIn(FlowPreview::class)
@HiltViewModel
class ServiceListViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val getServices: GetServicesUseCase,
    private val getFacilityDetails: GetFacilityDetailsUseCase,
    private val getDepartmentDetails: GetDepartmentDetailsUseCase,
) : ViewModel() {

    private val facilityId: String? = savedStateHandle[ScreenRoute.ARG_FACILITY_ID]
    private val departmentId: String? = savedStateHandle[ScreenRoute.ARG_DEPARTMENT_ID]

    private val _uiState = MutableStateFlow(ServiceListUiState())
    val uiState: StateFlow<ServiceListUiState> = _uiState.asStateFlow()

    private val searchFlow = MutableStateFlow("")
    private var fetchJob: Job? = null

    init {
        loadContextHeader()
        loadServices(reset = true, showMainLoader = true)
        viewModelScope.launch {
            searchFlow
                .drop(1)
                .debounce(SEARCH_DEBOUNCE_MS)
                .distinctUntilChanged()
                .collectLatest {
                    loadServices(reset = true, showMainLoader = true)
                }
        }
    }

    private fun loadContextHeader() {
        viewModelScope.launch {
            val deptName = if (departmentId != null) {
                (getDepartmentDetails(departmentId) as? AppResult.Success)?.data?.item?.departmentName
            } else {
                null
            }
            val facName = if (facilityId != null) {
                (getFacilityDetails(facilityId) as? AppResult.Success)?.data?.item?.facilityName
            } else {
                null
            }
            val label = listOfNotNull(facName, deptName).joinToString(" · ").takeIf { it.isNotEmpty() }
            if (label != null) {
                _uiState.update { it.copy(headerContextTitle = label) }
            }
        }
    }

    fun onSearchQueryChange(query: String) {
        _uiState.update { it.copy(searchQuery = query) }
        searchFlow.value = query.trim()
    }

    fun onServiceTypeSelected(serviceType: ServiceType?) {
        if (_uiState.value.selectedServiceType == serviceType) return
        _uiState.update { it.copy(selectedServiceType = serviceType) }
        loadServices(reset = true, showMainLoader = true)
    }

    fun refresh() = loadServices(reset = true, showMainLoader = false)

    fun retry() = loadServices(reset = true, showMainLoader = true)

    fun loadMore() {
        val current = _uiState.value
        if (current.isLoading || current.isLoadingMore || current.services.size >= current.total) {
            return
        }
        loadServices(reset = false, showMainLoader = false)
    }

    private fun loadServices(reset: Boolean, showMainLoader: Boolean) {
        fetchJob?.cancel()
        val current = _uiState.value
        val query = current.searchQuery.trim()
        val skip = if (reset) 0 else current.services.size

        _uiState.update { state ->
            state.copy(
                isLoading = if (reset && showMainLoader) true else state.isLoading,
                isRefreshing = reset && !showMainLoader,
                isLoadingMore = !reset,
                errorMessage = if (reset) null else state.errorMessage,
            )
        }

        fetchJob = viewModelScope.launch {
            when (
                val result = getServices(
                    facilityId = facilityId,
                    departmentId = departmentId,
                    serviceType = current.selectedServiceType,
                    skip = skip,
                    limit = PAGE_LIMIT,
                    search = query.takeIf { it.isNotEmpty() },
                )
            ) {
                is AppResult.Success -> {
                    val page = result.data
                    _uiState.update { prev ->
                        val merged = if (reset) page.items else (prev.services + page.items).distinctBy { it.id }
                        prev.copy(
                            services = merged,
                            total = page.total,
                            isLoading = false,
                            isRefreshing = false,
                            isLoadingMore = false,
                            isFromCache = page.isFromCache,
                            cachedAtEpochMs = page.cachedAtEpochMs,
                            errorMessage = null,
                        )
                    }
                }
                is AppResult.Error -> {
                    _uiState.update { prev ->
                        prev.copy(
                            isLoading = false,
                            isRefreshing = false,
                            isLoadingMore = false,
                            errorMessage = result.error.userMessage,
                        )
                    }
                }
            }
        }
    }

    private companion object {
        const val PAGE_LIMIT = 25
        const val SEARCH_DEBOUNCE_MS = 300L
    }
}
