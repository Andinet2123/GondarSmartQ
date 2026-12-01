package com.gondarsmartq.patient.features.clinics

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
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
import com.gondarsmartq.patient.data.models.ServiceType

@Composable
fun ServiceListScreen(
    onNavigateBack: () -> Unit,
    onSelectService: (String) -> Unit,
    viewModel: ServiceListViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    ServiceListContent(
        state = state,
        onSearchQueryChange = viewModel::onSearchQueryChange,
        onServiceTypeSelected = viewModel::onServiceTypeSelected,
        onRefresh = viewModel::refresh,
        onRetry = viewModel::retry,
        onLoadMore = viewModel::loadMore,
        onSelectService = onSelectService,
        onNavigateBack = onNavigateBack,
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ServiceListContent(
    state: ServiceListUiState,
    onSearchQueryChange: (String) -> Unit,
    onServiceTypeSelected: (ServiceType?) -> Unit,
    onRefresh: () -> Unit,
    onRetry: () -> Unit,
    onLoadMore: () -> Unit,
    onSelectService: (String) -> Unit,
    onNavigateBack: () -> Unit,
) {
    Scaffold(
        topBar = {
            GondarTopBar(title = "Medical Services", onNavigateBack = onNavigateBack)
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
                if (!state.headerContextTitle.isNullOrBlank()) {
                    Text(
                        text = state.headerContextTitle,
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.padding(start = 16.dp, end = 16.dp, top = 10.dp),
                    )
                }

                DirectorySearchField(
                    query = state.searchQuery,
                    placeholder = "Search medical services...",
                    onQueryChange = onSearchQueryChange,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 10.dp),
                )

                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState())
                        .padding(horizontal = 16.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    FilterChip(
                        selected = state.selectedServiceType == null,
                        onClick = { onServiceTypeSelected(null) },
                        label = { Text("All Types") },
                    )
                    ServiceType.entries.forEach { type ->
                        FilterChip(
                            selected = state.selectedServiceType == type,
                            onClick = { onServiceTypeSelected(type) },
                            label = { Text(type.displayLabel()) },
                        )
                    }
                }

                when {
                    state.isLoading -> LoadingStateBox(message = "Loading medical services...")
                    state.errorMessage != null && state.services.isEmpty() -> {
                        ErrorStateBox(
                            title = "Unable to Load Services",
                            message = state.errorMessage,
                            onRetry = onRetry,
                            modifier = Modifier.padding(16.dp),
                        )
                    }
                    state.services.isEmpty() -> {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(12.dp),
                        ) {
                            if (state.isFromCache) {
                                OfflineCacheBanner(cachedAtEpochMs = state.cachedAtEpochMs)
                            }
                            EmptyStateBox(
                                title = "No Medical Services Found",
                                message = "Try clearing the search query or selecting All Types.",
                            )
                        }
                    }
                    else -> {
                        LazyColumn(
                            modifier = Modifier.fillMaxSize(),
                            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
                            verticalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            if (state.isFromCache) {
                                item(key = "offline_banner") {
                                    OfflineCacheBanner(cachedAtEpochMs = state.cachedAtEpochMs)
                                }
                            }
                            items(
                                items = state.services,
                                key = { it.id },
                            ) { service ->
                                ServiceListCard(
                                    service = service,
                                    onClick = { onSelectService(service.id) },
                                )
                            }
                            item(key = "pagination") {
                                PaginationFooter(
                                    loadedCount = state.services.size,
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
