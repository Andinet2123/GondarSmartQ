package com.gondarsmartq.patient.features.clinics

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gondarsmartq.patient.core.ui.components.EmptyStateBox
import com.gondarsmartq.patient.core.ui.components.ErrorStateBox
import com.gondarsmartq.patient.core.ui.components.GondarTopBar
import com.gondarsmartq.patient.core.ui.components.LoadingStateBox

@Composable
fun ClinicDirectoryScreen(
    onNavigateBack: () -> Unit,
    onSelectFacility: (String) -> Unit,
    viewModel: ClinicDirectoryViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    ClinicDirectoryContent(
        state = state,
        onSearchQueryChange = viewModel::onSearchQueryChange,
        onRefresh = viewModel::refresh,
        onRetry = viewModel::retry,
        onLoadMore = viewModel::loadMore,
        onSelectFacility = onSelectFacility,
        onNavigateBack = onNavigateBack,
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ClinicDirectoryContent(
    state: ClinicDirectoryUiState,
    onSearchQueryChange: (String) -> Unit,
    onRefresh: () -> Unit,
    onRetry: () -> Unit,
    onLoadMore: () -> Unit,
    onSelectFacility: (String) -> Unit,
    onNavigateBack: () -> Unit,
) {
    Scaffold(
        topBar = {
            GondarTopBar(title = "Find a Clinic", onNavigateBack = onNavigateBack)
        },
        containerColor = MaterialTheme.colorScheme.background,
    ) { innerPadding ->
        PullToRefreshBox(
            isRefreshing = state.isRefreshing,
            onRefresh = onRefresh,
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
        ) {
            Column(modifier = Modifier.fillMaxSize()) {
                DirectorySearchField(
                    query = state.searchQuery,
                    placeholder = "Search clinic name or address...",
                    onQueryChange = onSearchQueryChange,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 10.dp),
                )

                when {
                    state.isLoading -> {
                        LoadingStateBox(message = "Loading Gondar health facilities...")
                    }

                    state.errorMessage != null && state.facilities.isEmpty() -> {
                        ErrorStateBox(
                            title = "Unable to Load Clinics",
                            message = state.errorMessage,
                            onRetry = onRetry,
                            modifier = Modifier.padding(16.dp),
                        )
                    }

                    state.facilities.isEmpty() -> {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(12.dp),
                        ) {
                            if (state.isFromCache) {
                                OfflineCacheBanner(cachedAtEpochMs = state.cachedAtEpochMs)
                            }
                            EmptyStateBox(
                                title = if (state.searchQuery.isNotBlank()) {
                                    "No Matching Clinics Found"
                                } else {
                                    "No Active Clinics Available"
                                },
                                message = if (state.searchQuery.isNotBlank()) {
                                    "No facilities matched \"${state.searchQuery}\". Try clearing the search filter."
                                } else {
                                    "No active health facilities were returned by the GondarSmartQ server."
                                },
                            )
                        }
                    }

                    else -> {
                        LazyColumn(
                            modifier = Modifier.fillMaxSize(),
                            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
                            verticalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            if (state.isFromCache) {
                                item(key = "offline_banner") {
                                    OfflineCacheBanner(cachedAtEpochMs = state.cachedAtEpochMs)
                                }
                            }
                            if (state.errorMessage != null) {
                                item(key = "inline_error") {
                                    ErrorStateBox(
                                        title = "Refresh Failed",
                                        message = state.errorMessage,
                                        onRetry = onRetry,
                                    )
                                }
                            }
                            items(
                                items = state.facilities,
                                key = { it.id },
                            ) { facility ->
                                FacilityListCard(
                                    facility = facility,
                                    onClick = { onSelectFacility(facility.id) },
                                )
                            }
                            item(key = "pagination") {
                                PaginationFooter(
                                    loadedCount = state.facilities.size,
                                    totalCount = state.total,
                                    isLoadingMore = state.isLoadingMore,
                                    onLoadMore = onLoadMore,
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
