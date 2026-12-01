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
import androidx.compose.material3.Text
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
fun DepartmentListScreen(
    onNavigateBack: () -> Unit,
    onSelectDepartment: (facilityId: String, departmentId: String) -> Unit,
    viewModel: DepartmentListViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    DepartmentListContent(
        state = state,
        onSearchQueryChange = viewModel::onSearchQueryChange,
        onRefresh = viewModel::refresh,
        onRetry = viewModel::retry,
        onLoadMore = viewModel::loadMore,
        onSelectDepartment = { deptId -> onSelectDepartment(viewModel.facilityId, deptId) },
        onNavigateBack = onNavigateBack,
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DepartmentListContent(
    state: DepartmentListUiState,
    onSearchQueryChange: (String) -> Unit,
    onRefresh: () -> Unit,
    onRetry: () -> Unit,
    onLoadMore: () -> Unit,
    onSelectDepartment: (String) -> Unit,
    onNavigateBack: () -> Unit,
) {
    Scaffold(
        topBar = {
            GondarTopBar(title = "Clinical Departments", onNavigateBack = onNavigateBack)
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
                if (!state.facilityName.isNullOrBlank()) {
                    Text(
                        text = state.facilityName,
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.padding(start = 16.dp, end = 16.dp, top = 10.dp),
                    )
                }

                DirectorySearchField(
                    query = state.searchQuery,
                    placeholder = "Filter departments...",
                    onQueryChange = onSearchQueryChange,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 10.dp),
                )

                when {
                    state.isLoading -> LoadingStateBox(message = "Loading clinical departments...")
                    state.errorMessage != null && state.departments.isEmpty() -> {
                        ErrorStateBox(
                            title = "Unable to Load Departments",
                            message = state.errorMessage,
                            onRetry = onRetry,
                            modifier = Modifier.padding(16.dp),
                        )
                    }
                    state.departments.isEmpty() -> {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(12.dp),
                        ) {
                            if (state.isFromCache) {
                                OfflineCacheBanner(cachedAtEpochMs = state.cachedAtEpochMs)
                            }
                            EmptyStateBox(
                                title = "No Departments Found",
                                message = if (state.searchQuery.isNotBlank()) {
                                    "No departments matched \"${state.searchQuery}\"."
                                } else {
                                    "No active clinical departments were found for this facility."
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
                            items(
                                items = state.departments,
                                key = { it.id },
                            ) { dept ->
                                DepartmentListCard(
                                    department = dept,
                                    onClick = { onSelectDepartment(dept.id) },
                                )
                            }
                            item(key = "pagination") {
                                PaginationFooter(
                                    loadedCount = state.departments.size,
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
