package com.gondarsmartq.patient.features.clinics

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gondarsmartq.patient.core.common.DateTimeFormatterUtil
import com.gondarsmartq.patient.core.ui.components.ErrorStateBox
import com.gondarsmartq.patient.core.ui.components.FoundationNoticeBanner
import com.gondarsmartq.patient.core.ui.components.GondarTopBar
import com.gondarsmartq.patient.core.ui.components.LoadingStateBox
import com.gondarsmartq.patient.core.ui.components.PrimaryActionButton
import com.gondarsmartq.patient.data.models.ServiceType

@Composable
fun ServiceDetailScreen(
    onNavigateBack: () -> Unit,
    onOpenFacility: (String) -> Unit,
    onBookService: (facilityId: String, departmentId: String, serviceId: String) -> Unit = { _, _, _ -> },
    viewModel: ServiceDetailViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    ServiceDetailContent(
        state = state,
        onRetry = viewModel::loadDetails,
        onNavigateBack = onNavigateBack,
        onOpenFacility = onOpenFacility,
        onBookService = onBookService,
    )
}

@Composable
fun ServiceDetailContent(
    state: ServiceDetailUiState,
    onRetry: () -> Unit,
    onNavigateBack: () -> Unit,
    onOpenFacility: (String) -> Unit,
    onBookService: (facilityId: String, departmentId: String, serviceId: String) -> Unit = { _, _, _ -> },
) {
    Scaffold(
        topBar = {
            GondarTopBar(
                title = state.service?.serviceName ?: "Service Details",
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
                state.isLoading -> LoadingStateBox(message = "Loading medical service details...")
                state.errorMessage != null || state.service == null -> {
                    ErrorStateBox(
                        title = "Unable to Load Service",
                        message = state.errorMessage ?: "Service not found.",
                        onRetry = onRetry,
                    )
                }
                else -> {
                    val service = state.service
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
                            verticalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            Text(
                                text = service.serviceName,
                                style = MaterialTheme.typography.headlineMedium,
                            )
                            Row(
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                ServiceTypeBadge(serviceType = service.serviceType)
                                StatusChipBadge(isActive = service.isActive)
                            }
                            ServiceMetadataRow(
                                label = "Consultation Time",
                                value = "${service.averageConsultationMinutes.toInt()} minutes (avg)",
                            )
                            ServiceMetadataRow(
                                label = "Last Updated",
                                value = DateTimeFormatterUtil.formatInstantToClinicTime(service.updatedAt),
                            )
                        }
                    }

                    if (state.department != null) {
                        Card(
                            modifier = Modifier.fillMaxWidth(),
                            shape = MaterialTheme.shapes.medium,
                            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
                        ) {
                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(6.dp),
                            ) {
                                Text(
                                    text = "Department",
                                    style = MaterialTheme.typography.labelMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                                Text(
                                    text = state.department.departmentName,
                                    style = MaterialTheme.typography.titleMedium,
                                )
                                if (!state.department.description.isNullOrBlank()) {
                                    Text(
                                        text = state.department.description,
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                }
                            }
                        }
                    }

                    if (state.facility != null) {
                        Card(
                            modifier = Modifier.fillMaxWidth(),
                            shape = MaterialTheme.shapes.medium,
                            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
                        ) {
                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(6.dp),
                            ) {
                                Text(
                                    text = "Health Facility",
                                    style = MaterialTheme.typography.labelMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                                Text(
                                    text = state.facility.facilityName,
                                    style = MaterialTheme.typography.titleMedium,
                                )
                                Text(
                                    text = state.facility.address,
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                                Text(
                                    text = state.facility.contactPhone,
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                                OutlinedButton(
                                    onClick = { onOpenFacility(state.facility.id) },
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(top = 6.dp),
                                    shape = MaterialTheme.shapes.medium,
                                ) {
                                    Text("View Facility Details")
                                }
                            }
                        }
                    }

                    if (service.serviceType == ServiceType.EMERGENCY) {
                        FoundationNoticeBanner(
                            title = "Emergency Walk-In Service",
                            message = "Emergency services require immediate in-person triage and cannot be scheduled as future appointments.",
                        )
                    } else if (service.isActive && state.department != null && state.facility != null) {
                        PrimaryActionButton(
                            text = "Book Appointment for This Service",
                            onClick = {
                                onBookService(
                                    state.facility.id,
                                    state.department.id,
                                    service.id,
                                )
                            },
                        )
                    } else {
                        FoundationNoticeBanner(
                            title = "Service Currently Unavailable",
                            message = "This medical service is currently inactive and cannot be scheduled.",
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ServiceMetadataRow(label: String, value: String) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(modifier = Modifier.width(8.dp))
        Text(
            text = value,
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.Medium,
        )
    }
}
