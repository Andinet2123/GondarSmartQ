package com.gondarsmartq.patient.features.clinics

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.navigation.ScreenRoute
import com.gondarsmartq.patient.domain.models.Department
import com.gondarsmartq.patient.domain.usecases.GetDepartmentsUseCase
import com.gondarsmartq.patient.domain.usecases.GetFacilityDetailsUseCase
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

data class DepartmentListUiState(
    val facilityName: String? = null,
    val departments: List<Department> = emptyList(),
    val total: Int = 0,
    val searchQuery: String = "",
    val isLoading: Boolean = true,
    val isRefreshing: Boolean = false,
    val isLoadingMore: Boolean = false,
    val isFromCache: Boolean = false,
    val cachedAtEpochMs: Long? = null,
    val errorMessage: String? = null,
)

@OptIn(FlowPreview::class)
@HiltViewModel
class DepartmentListViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val getFacilityDetails: GetFacilityDetailsUseCase,
    private val getDepartments: GetDepartmentsUseCase,
) : ViewModel() {

    val facilityId: String = checkNotNull(savedStateHandle[ScreenRoute.ARG_FACILITY_ID])

    private val _uiState = MutableStateFlow(DepartmentListUiState())
    val uiState: StateFlow<DepartmentListUiState> = _uiState.asStateFlow()

    private val searchFlow = MutableStateFlow("")
    private var fetchJob: Job? = null

    init {
        loadFacilityTitle()
        loadDepartments(reset = true, showMainLoader = true)
        viewModelScope.launch {
            searchFlow
                .drop(1)
                .debounce(SEARCH_DEBOUNCE_MS)
                .distinctUntilChanged()
                .collectLatest {
                    loadDepartments(reset = true, showMainLoader = true)
                }
        }
    }

    private fun loadFacilityTitle() {
        viewModelScope.launch {
            val res = getFacilityDetails(facilityId)
            if (res is AppResult.Success) {
                _uiState.update { it.copy(facilityName = res.data.item.facilityName) }
            }
        }
    }

    fun onSearchQueryChange(query: String) {
        _uiState.update { it.copy(searchQuery = query) }
        searchFlow.value = query.trim()
    }

    fun refresh() = loadDepartments(reset = true, showMainLoader = false)

    fun retry() = loadDepartments(reset = true, showMainLoader = true)

    fun loadMore() {
        val current = _uiState.value
        if (current.isLoading || current.isLoadingMore || current.departments.size >= current.total) {
            return
        }
        loadDepartments(reset = false, showMainLoader = false)
    }

    private fun loadDepartments(reset: Boolean, showMainLoader: Boolean) {
        fetchJob?.cancel()
        val query = _uiState.value.searchQuery.trim()
        val skip = if (reset) 0 else _uiState.value.departments.size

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
                val result = getDepartments(
                    facilityId = facilityId,
                    skip = skip,
                    limit = PAGE_LIMIT,
                    search = query.takeIf { it.isNotEmpty() },
                )
            ) {
                is AppResult.Success -> {
                    val page = result.data
                    _uiState.update { prev ->
                        val merged = if (reset) page.items else (prev.departments + page.items).distinctBy { it.id }
                        prev.copy(
                            departments = merged,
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
