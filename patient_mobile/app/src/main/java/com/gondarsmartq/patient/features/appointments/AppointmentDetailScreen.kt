package com.gondarsmartq.patient.features.appointments

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gondarsmartq.patient.core.common.DateTimeFormatterUtil
import com.gondarsmartq.patient.core.ui.components.EmptyStateBox
import com.gondarsmartq.patient.core.ui.components.ErrorStateBox
import com.gondarsmartq.patient.core.ui.components.FoundationNoticeBanner
import com.gondarsmartq.patient.core.ui.components.GondarTopBar
import com.gondarsmartq.patient.core.ui.components.LoadingStateBox
import com.gondarsmartq.patient.core.ui.components.PrimaryActionButton
import com.gondarsmartq.patient.domain.models.AppointmentAuditLog
import com.gondarsmartq.patient.domain.models.AvailableSlot
import java.time.LocalDate

@Composable
fun AppointmentDetailScreen(
    onNavigateBack: () -> Unit,
    viewModel: AppointmentDetailViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    AppointmentDetailContent(
        state = state,
        onNavigateBack = onNavigateBack,
        onRetry = viewModel::loadAppointment,
        onOpenCancelDialog = viewModel::openCancelDialog,
        onCancelReasonChange = viewModel::updateCancelReason,
        onConfirmCancel = viewModel::submitCancel,
        onDismissCancelDialog = viewModel::dismissCancelDialog,
        onOpenRescheduleDialog = viewModel::openRescheduleDialog,
        onSelectRescheduleDate = viewModel::selectRescheduleDate,
        onSelectRescheduleProviderFilter = viewModel::selectRescheduleProviderFilter,
        onSelectRescheduleSlot = viewModel::selectRescheduleSlot,
        onRescheduleReasonChange = viewModel::updateRescheduleReason,
        onRefreshRescheduleSlots = viewModel::loadRescheduleAvailability,
        onConfirmReschedule = viewModel::submitReschedule,
        onDismissRescheduleDialog = viewModel::dismissRescheduleDialog,
    )
}

@Composable
fun AppointmentDetailContent(
    state: AppointmentDetailUiState,
    onNavigateBack: () -> Unit,
    onRetry: () -> Unit,
    onOpenCancelDialog: () -> Unit,
    onCancelReasonChange: (String) -> Unit,
    onConfirmCancel: () -> Unit,
    onDismissCancelDialog: () -> Unit,
    onOpenRescheduleDialog: () -> Unit,
    onSelectRescheduleDate: (LocalDate) -> Unit,
    onSelectRescheduleProviderFilter: (String?) -> Unit,
    onSelectRescheduleSlot: (AvailableSlot) -> Unit,
    onRescheduleReasonChange: (String) -> Unit,
    onRefreshRescheduleSlots: () -> Unit,
    onConfirmReschedule: () -> Unit,
    onDismissRescheduleDialog: () -> Unit,
) {
    Scaffold(
        topBar = {
            GondarTopBar(
                title = state.appointment?.referenceNumber ?: "Appointment Details",
                onNavigateBack = onNavigateBack,
            )
        },
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            when {
                state.isLoading -> {
                    LoadingStateBox("Loading appointment details...")
                }
                !state.errorMessage.isNullOrBlank() && state.appointment == null -> {
                    ErrorStateBox(
                        title = "Unable to load appointment",
                        message = state.errorMessage,
                        onRetry = onRetry,
                    )
                }
                state.appointment != null -> {
                    val appointment = state.appointment

                    if (!state.actionBannerMessage.isNullOrBlank()) {
                        FoundationNoticeBanner(
                            title = "Appointment Updated",
                            message = state.actionBannerMessage,
                        )
                    }

                    // Header summary card
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        shape = MaterialTheme.shapes.medium,
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                    ) {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Text(
                                    text = appointment.serviceName,
                                    style = MaterialTheme.typography.titleLarge,
                                    fontWeight = FontWeight.SemiBold,
                                    modifier = Modifier.weight(1f),
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                AppointmentStatusBadge(status = appointment.status)
                            }
                            HorizontalDivider()
                            DetailRow("Reference", appointment.referenceNumber)
                            DetailRow("Facility", appointment.facilityName)
                            DetailRow("Department", appointment.departmentName)
                            DetailRow("Provider", appointment.providerName)
                            DetailRow(
                                "Start Time",
                                "${DateTimeFormatterUtil.formatInstantToClinicTime(appointment.scheduledAtClinic)} (EAT)",
                            )
                            DetailRow(
                                "End Time",
                                "${DateTimeFormatterUtil.formatInstantToClinicTime(appointment.scheduledEndAtUtc)} (EAT)",
                            )
                            if (!appointment.patientNotes.isNullOrBlank()) {
                                DetailRow("Your Notes", appointment.patientNotes)
                            }
                            if (!appointment.cancellationReason.isNullOrBlank()) {
                                DetailRow("Cancellation Reason", appointment.cancellationReason)
                            }
                            if (!appointment.cancelledAt.isNullOrBlank()) {
                                DetailRow(
                                    "Cancelled At",
                                    DateTimeFormatterUtil.formatInstantToClinicTime(appointment.cancelledAt),
                                )
                            }
                            if (!appointment.checkedInAt.isNullOrBlank()) {
                                DetailRow(
                                    "Checked In At",
                                    DateTimeFormatterUtil.formatInstantToClinicTime(appointment.checkedInAt),
                                )
                            }
                            if (!appointment.completedAt.isNullOrBlank()) {
                                DetailRow(
                                    "Completed At",
                                    DateTimeFormatterUtil.formatInstantToClinicTime(appointment.completedAt),
                                )
                            }
                        }
                    }

                    // Action Buttons strictly gated by BOOKED / CONFIRMED status
                    if (appointment.canReschedule || appointment.canCancel) {
                        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            if (appointment.canReschedule) {
                                PrimaryActionButton(
                                    text = "Reschedule Appointment",
                                    onClick = onOpenRescheduleDialog,
                                )
                            }
                            if (appointment.canCancel) {
                                OutlinedButton(
                                    onClick = onOpenCancelDialog,
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .height(48.dp),
                                    shape = MaterialTheme.shapes.medium,
                                    colors = ButtonDefaults.outlinedButtonColors(
                                        contentColor = MaterialTheme.colorScheme.error,
                                    ),
                                ) {
                                    Text("Cancel Appointment")
                                }
                            }
                        }
                    } else {
                        FoundationNoticeBanner(
                            title = "Status Locked",
                            message = "Appointments with status ${appointment.status.displayLabel()} can no longer be cancelled or rescheduled.",
                        )
                    }

                    // Audit Trail
                    if (appointment.auditLogs.isNotEmpty()) {
                        Text(
                            text = "Status History",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.SemiBold,
                        )
                        Card(
                            modifier = Modifier.fillMaxWidth(),
                            shape = MaterialTheme.shapes.medium,
                            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                        ) {
                            Column(
                                modifier = Modifier.padding(16.dp),
                                verticalArrangement = Arrangement.spacedBy(12.dp),
                            ) {
                                appointment.auditLogs.forEachIndexed { idx, log ->
                                    AuditLogItemRow(log)
                                    if (idx < appointment.auditLogs.lastIndex) {
                                        HorizontalDivider()
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    if (state.showCancelDialog) {
        AppointmentCancelDialog(
            reason = state.cancelReason,
            isSubmitting = state.isCancelling,
            errorMessage = state.cancelErrorMessage,
            onReasonChange = onCancelReasonChange,
            onConfirm = onConfirmCancel,
            onDismiss = onDismissCancelDialog,
        )
    }

    if (state.showRescheduleDialog) {
        RescheduleAppointmentDialog(
            state = state,
            onSelectDate = onSelectRescheduleDate,
            onSelectProviderFilter = onSelectRescheduleProviderFilter,
            onSelectSlot = onSelectRescheduleSlot,
            onReasonChange = onRescheduleReasonChange,
            onRefreshSlots = onRefreshRescheduleSlots,
            onConfirm = onConfirmReschedule,
            onDismiss = onDismissRescheduleDialog,
        )
    }
}

@Composable
private fun DetailRow(label: String, value: String) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(modifier = Modifier.width(12.dp))
        Text(
            text = value,
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.Medium,
        )
    }
}

@Composable
private fun AuditLogItemRow(log: AppointmentAuditLog) {
    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(
                text = log.action.replace("_", " "),
                style = MaterialTheme.typography.labelLarge,
                fontWeight = FontWeight.SemiBold,
            )
            Text(
                text = DateTimeFormatterUtil.formatInstantToClinicTime(log.createdAt),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        val transition = if (log.fromStatus != null) {
            "${log.fromStatus} -> ${log.toStatus}"
        } else {
            log.toStatus
        }
        Text(
            text = transition,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.primary,
        )
        if (!log.notes.isNullOrBlank()) {
            Text(
                text = log.notes,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun RescheduleAppointmentDialog(
    state: AppointmentDetailUiState,
    onSelectDate: (LocalDate) -> Unit,
    onSelectProviderFilter: (String?) -> Unit,
    onSelectSlot: (AvailableSlot) -> Unit,
    onReasonChange: (String) -> Unit,
    onRefreshSlots: () -> Unit,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit,
) {
    AlertDialog(
        onDismissRequest = { if (!state.isRescheduling) onDismiss() },
        title = { Text("Reschedule Appointment") },
        text = {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(max = 460.dp)
                    .verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                ClinicDateSelectorRow(
                    selectedDate = state.rescheduleDate,
                    onSelectDate = onSelectDate,
                )

                when {
                    state.isRescheduleSlotsLoading -> {
                        LoadingStateBox("Loading live open slots...")
                    }
                    state.rescheduleSlots.isEmpty() -> {
                        EmptyStateBox(
                            title = "No Slots Available",
                            message = state.rescheduleErrorMessage ?: "Try choosing another clinic day.",
                        )
                    }
                    else -> {
                        SlotPickerSection(
                            slots = state.rescheduleSlots,
                            selectedProviderId = state.selectedRescheduleProviderId,
                            selectedSlot = state.selectedRescheduleSlot,
                            onSelectProviderFilter = onSelectProviderFilter,
                            onSelectSlot = onSelectSlot,
                        )
                    }
                }

                OutlinedTextField(
                    value = state.rescheduleReason,
                    onValueChange = onReasonChange,
                    label = { Text("Reschedule Reason (Optional)") },
                    supportingText = { Text("${state.rescheduleReason.length}/500 characters") },
                    minLines = 2,
                    maxLines = 3,
                    enabled = !state.isRescheduling,
                    modifier = Modifier.fillMaxWidth(),
                )

                if (!state.rescheduleErrorMessage.isNullOrBlank() && state.rescheduleSlots.isNotEmpty()) {
                    Text(
                        text = state.rescheduleErrorMessage,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.error,
                    )
                }
            }
        },
        confirmButton = {
            Button(
                onClick = onConfirm,
                enabled = state.selectedRescheduleSlot != null && !state.isRescheduling,
            ) {
                Text(if (state.isRescheduling) "Saving..." else "Confirm Reschedule")
            }
        },
        dismissButton = {
            Row {
                TextButton(
                    onClick = onRefreshSlots,
                    enabled = !state.isRescheduling && !state.isRescheduleSlotsLoading,
                ) {
                    Text("Refresh")
                }
                TextButton(
                    onClick = onDismiss,
                    enabled = !state.isRescheduling,
                ) {
                    Text("Close")
                }
            }
        },
    )
}
