package com.gondarsmartq.patient.features.appointments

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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gondarsmartq.patient.core.ui.components.EmptyStateBox
import com.gondarsmartq.patient.core.ui.components.ErrorStateBox
import com.gondarsmartq.patient.core.ui.components.GondarTopBar
import com.gondarsmartq.patient.core.ui.components.LoadingStateBox
import com.gondarsmartq.patient.data.models.AppointmentStatus

@Composable
fun MyAppointmentsScreen(
    onNavigateBack: () -> Unit,
    onBookAppointment: () -> Unit,
    onSelectAppointment: (String) -> Unit,
    viewModel: MyAppointmentsViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val lifecycleOwner = LocalLifecycleOwner.current
    var skippedInitialResume by remember { mutableStateOf(false) }

    DisposableEffect(lifecycleOwner, viewModel) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) {
                if (skippedInitialResume) {
                    viewModel.refreshSilently()
                } else {
                    skippedInitialResume = true
                }
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
    }

    MyAppointmentsContent(
        state = state,
        onNavigateBack = onNavigateBack,
        onBookAppointment = onBookAppointment,
        onSelectStatus = viewModel::selectStatusFilter,
        onRefresh = viewModel::refresh,
        onRetry = { viewModel.loadAppointments(isRefresh = false) },
        onLoadMore = viewModel::loadMore,
        onSelectAppointment = onSelectAppointment,
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MyAppointmentsContent(
    state: MyAppointmentsUiState,
    onNavigateBack: () -> Unit,
    onBookAppointment: () -> Unit,
    onSelectStatus: (AppointmentStatus?) -> Unit,
    onRefresh: () -> Unit,
    onRetry: () -> Unit,
    onLoadMore: () -> Unit,
    onSelectAppointment: (String) -> Unit,
) {
    Scaffold(
        topBar = {
            GondarTopBar(
                title = "My Appointments",
                onNavigateBack = onNavigateBack,
            )
        },
        floatingActionButton = {
            FloatingActionButton(
                onClick = onBookAppointment,
                containerColor = MaterialTheme.colorScheme.primary,
                contentColor = MaterialTheme.colorScheme.onPrimary,
            ) {
                Icon(
                    imageVector = Icons.Filled.Add,
                    contentDescription = "Book Appointment",
                )
            }
        },
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
        ) {
            StatusFilterRow(
                selectedStatus = state.selectedStatus,
                onSelectStatus = onSelectStatus,
            )

            PullToRefreshBox(
                isRefreshing = state.isRefreshing,
                onRefresh = onRefresh,
                modifier = Modifier.fillMaxSize(),
            ) {
                when {
                    state.isLoading && state.appointments.isEmpty() -> {
                        LoadingStateBox(
                            message = "Loading your appointments...",
                            modifier = Modifier.padding(16.dp),
                        )
                    }
                    !state.errorMessage.isNullOrBlank() && state.appointments.isEmpty() -> {
                        Column(modifier = Modifier.padding(20.dp)) {
                            ErrorStateBox(
                                title = "Unable to load appointments",
                                message = state.errorMessage,
                                onRetry = onRetry,
                            )
                        }
                    }
                    state.appointments.isEmpty() -> {
                        Column(
                            modifier = Modifier.padding(20.dp),
                            verticalArrangement = Arrangement.spacedBy(12.dp),
                        ) {
                            EmptyStateBox(
                                title = "No Appointments Yet",
                                message = if (state.selectedStatus == null) {
                                    "You have not booked any appointments yet. Tap the + button to schedule a clinic visit."
                                } else {
                                    "No appointments found with status ${state.selectedStatus.displayLabel()}."
                                },
                            )
                            OutlinedButton(
                                onClick = onBookAppointment,
                                modifier = Modifier.fillMaxWidth(),
                                shape = MaterialTheme.shapes.medium,
                            ) {
                                Text("Book an Appointment")
                            }
                        }
                    }
                    else -> {
                        LazyColumn(
                            modifier = Modifier.fillMaxSize(),
                            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 88.dp),
                            verticalArrangement = Arrangement.spacedBy(12.dp),
                        ) {
                            item {
                                Text(
                                    text = "Showing ${state.appointments.size} of ${state.total} appointments",
                                    style = MaterialTheme.typography.labelMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }

                            items(
                                items = state.appointments,
                                key = { it.id },
                            ) { appointment ->
                                AppointmentListCard(
                                    appointment = appointment,
                                    onClick = { onSelectAppointment(appointment.id) },
                                )
                            }

                            if (!state.errorMessage.isNullOrBlank()) {
                                item {
                                    ErrorStateBox(
                                        title = "Update Notice",
                                        message = state.errorMessage,
                                        onRetry = onRetry,
                                    )
                                }
                            }

                            if (state.hasMore) {
                                item {
                                    OutlinedButton(
                                        onClick = onLoadMore,
                                        enabled = !state.isLoadingMore,
                                        modifier = Modifier.fillMaxWidth(),
                                        shape = MaterialTheme.shapes.medium,
                                    ) {
                                        Text(if (state.isLoadingMore) "Loading more..." else "Load More Appointments")
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun StatusFilterRow(
    selectedStatus: AppointmentStatus?,
    onSelectStatus: (AppointmentStatus?) -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .horizontalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 8.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        FilterChip(
            selected = selectedStatus == null,
            onClick = { onSelectStatus(null) },
            label = { Text("All") },
        )
        AppointmentStatus.entries.forEach { status ->
            FilterChip(
                selected = selectedStatus == status,
                onClick = { onSelectStatus(status) },
                label = { Text(status.displayLabel()) },
            )
        }
    }
}
