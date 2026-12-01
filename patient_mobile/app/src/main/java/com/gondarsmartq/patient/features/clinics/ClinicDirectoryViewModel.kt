package com.gondarsmartq.patient.features.clinics

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.domain.models.Facility
import com.gondarsmartq.patient.domain.usecases.GetFacilitiesUseCase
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

data class ClinicDirectoryUiState(
    val facilities: List<Facility> = emptyList(),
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
class ClinicDirectoryViewModel @Inject constructor(
    private val getFacilities: GetFacilitiesUseCase,
) : ViewModel() {

    private val _uiState = MutableStateFlow(ClinicDirectoryUiState())
    val uiState: StateFlow<ClinicDirectoryUiState> = _uiState.asStateFlow()

    private val searchFlow = MutableStateFlow("")
    private var fetchJob: Job? = null

    init {
        loadFacilities(reset = true, showMainLoader = true)
        viewModelScope.launch {
            searchFlow
                .drop(1)
                .debounce(SEARCH_DEBOUNCE_MS)
                .distinctUntilChanged()
                .collectLatest {
                    loadFacilities(reset = true, showMainLoader = true)
                }
        }
    }

    fun onSearchQueryChange(query: String) {
        _uiState.update { it.copy(searchQuery = query) }
        searchFlow.value = query.trim()
    }

    fun refresh() {
        loadFacilities(reset = true, showMainLoader = false)
    }

    fun retry() {
        loadFacilities(reset = true, showMainLoader = true)
    }

    fun loadMore() {
        val current = _uiState.value
        if (current.isLoading || current.isLoadingMore || current.facilities.size >= current.total) {
            return
        }
        loadFacilities(reset = false, showMainLoader = false)
    }

    private fun loadFacilities(reset: Boolean, showMainLoader: Boolean) {
        fetchJob?.cancel()
        val currentQuery = _uiState.value.searchQuery.trim()
        val skip = if (reset) 0 else _uiState.value.facilities.size

        _uiState.update { state ->
            state.copy(
                isLoading = if (reset && showMainLoader) true else state.isLoading,
                isRefreshing = if (reset && !showMainLoader) true else false,
                isLoadingMore = !reset,
                errorMessage = if (reset) null else state.errorMessage,
            )
        }

        fetchJob = viewModelScope.launch {
            when (
                val result = getFacilities(
                    skip = skip,
                    limit = PAGE_LIMIT,
                    search = currentQuery.takeIf { it.isNotEmpty() },
                )
            ) {
                is AppResult.Success -> {
                    val page = result.data
                    _uiState.update { prev ->
                        val merged = if (reset) page.items else (prev.facilities + page.items).distinctBy { it.id }
                        prev.copy(
                            facilities = merged,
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
        const val PAGE_LIMIT = 20
        const val SEARCH_DEBOUNCE_MS = 300L
    }
}
