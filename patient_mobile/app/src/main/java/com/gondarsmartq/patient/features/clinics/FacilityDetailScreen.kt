package com.gondarsmartq.patient.features.clinics

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.Phone
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gondarsmartq.patient.core.common.DateTimeFormatterUtil
import com.gondarsmartq.patient.core.ui.components.EmptyStateBox
import com.gondarsmartq.patient.core.ui.components.ErrorStateBox
import com.gondarsmartq.patient.core.ui.components.GondarTopBar
import com.gondarsmartq.patient.core.ui.components.LoadingStateBox

@Composable
fun FacilityDetailScreen(
    onNavigateBack: () -> Unit,
    onBrowseDepartments: (String) -> Unit,
    onBrowseFacilityServices: (String) -> Unit,
    onSelectDepartment: (facilityId: String, departmentId: String) -> Unit,
    onSelectService: (String) -> Unit,
    viewModel: FacilityDetailViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    FacilityDetailContent(
        state = state,
        onRetry = viewModel::loadDetails,
        onNavigateBack = onNavigateBack,
        onBrowseDepartments = { onBrowseDepartments(viewModel.facilityId) },
        onBrowseFacilityServices = { onBrowseFacilityServices(viewModel.facilityId) },
        onSelectDepartment = { deptId -> onSelectDepartment(viewModel.facilityId, deptId) },
        onSelectService = onSelectService,
    )
}

@Composable
fun FacilityDetailContent(
    state: FacilityDetailUiState,
    onRetry: () -> Unit,
    onNavigateBack: () -> Unit,
    onBrowseDepartments: () -> Unit,
    onBrowseFacilityServices: () -> Unit,
    onSelectDepartment: (String) -> Unit,
    onSelectService: (String) -> Unit,
) {
    Scaffold(
        topBar = {
            GondarTopBar(
                title = state.facility?.facilityName ?: "Facility Details",
                onNavigateBack = onNavigateBack,
            )
        },
        containerColor = MaterialTheme.colorScheme.background,
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            when {
                state.isLoading -> LoadingStateBox(message = "Loading facility details...")
                state.errorMessage != null || state.facility == null -> {
                    ErrorStateBox(
                        title = "Unable to Load Facility",
                        message = state.errorMessage ?: "Facility not found.",
                        onRetry = onRetry,
                    )
                }
                else -> {
                    val facility = state.facility
                    if (state.isFromCache) {
                        OfflineCacheBanner(cachedAtEpochMs = state.cachedAtEpochMs)
                    }

                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = MaterialTheme.shapes.medium,
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
                    ) {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Text(
                                    text = facility.facilityName,
                                    style = MaterialTheme.typography.headlineMedium,
                                    modifier = Modifier.weight(1f),
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                StatusChipBadge(isActive = facility.isActive)
                            }
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Icon(
                                    imageVector = Icons.Outlined.LocationOn,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.size(16.dp),
                                )
                                Spacer(modifier = Modifier.width(6.dp))
                                Text(
                                    text = facility.address,
                                    style = MaterialTheme.typography.bodyLarge,
                                )
                            }
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Icon(
                                    imageVector = Icons.Outlined.Phone,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.size(16.dp),
                                )
                                Spacer(modifier = Modifier.width(6.dp))
                                Text(
                                    text = facility.contactPhone,
                                    style = MaterialTheme.typography.bodyLarge,
                                )
                            }
                            Text(
                                text = "Updated: ${DateTimeFormatterUtil.formatInstantToClinicTime(facility.updatedAt)}",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        OutlinedButton(
                            onClick = onBrowseDepartments,
                            modifier = Modifier.weight(1f),
                            shape = MaterialTheme.shapes.medium,
                        ) {
                            Text("Departments (${state.departmentTotal})")
                        }
                        Button(
                            onClick = onBrowseFacilityServices,
                            modifier = Modifier.weight(1f),
                            shape = MaterialTheme.shapes.medium,
                        ) {
                            Text("Services (${state.serviceTotal})")
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = "Clinical Departments",
                            style = MaterialTheme.typography.titleLarge,
                        )
                        if (state.departmentTotal > 0) {
                            TextButton(onClick = onBrowseDepartments) {
                                Text("View All")
                            }
                        }
                    }

                    if (state.departments.isEmpty()) {
                        EmptyStateBox(
                            title = "No Active Departments",
                            message = "This facility has no active clinical departments currently listed.",
                        )
                    } else {
                        state.departments.take(5).forEach { dept ->
                            DepartmentListCard(
                                department = dept,
                                onClick = { onSelectDepartment(dept.id) },
                            )
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = "Available Services",
                            style = MaterialTheme.typography.titleLarge,
                        )
                        if (state.serviceTotal > 0) {
                            TextButton(onClick = onBrowseFacilityServices) {
                                Text("Filter All")
                            }
                        }
                    }

                    if (state.servicesPreview.isEmpty()) {
                        EmptyStateBox(
                            title = "No Active Medical Services",
                            message = "No active medical services are listed for this facility.",
                        )
                    } else {
                        state.servicesPreview.take(5).forEach { svc ->
                            ServiceListCard(
                                service = svc,
                                onClick = { onSelectService(svc.id) },
                            )
                        }
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                }
            }
        }
    }
}
