package com.gondarsmartq.patient.features.appointments

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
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
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.MenuAnchorType
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gondarsmartq.patient.core.common.DateTimeFormatterUtil
import com.gondarsmartq.patient.core.ui.components.EmptyStateBox
import com.gondarsmartq.patient.core.ui.components.ErrorStateBox
import com.gondarsmartq.patient.core.ui.components.GondarTopBar
import com.gondarsmartq.patient.core.ui.components.LoadingStateBox
import com.gondarsmartq.patient.core.ui.components.PrimaryActionButton
import com.gondarsmartq.patient.domain.models.Appointment
import com.gondarsmartq.patient.domain.models.AvailableSlot
import com.gondarsmartq.patient.domain.models.Department
import com.gondarsmartq.patient.domain.models.Facility
import com.gondarsmartq.patient.domain.models.MedicalService
import java.time.LocalDate

@Composable
fun BookAppointmentScreen(
    onNavigateBack: () -> Unit,
    onAppointmentBookedOpenDetails: (String) -> Unit,
    onViewMyAppointments: () -> Unit,
    viewModel: BookAppointmentViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    BookAppointmentContent(
        state = state,
        onNavigateBack = onNavigateBack,
        onRetryInitial = viewModel::initializeSelection,
        onSelectFacility = viewModel::selectFacility,
        onSelectDepartment = viewModel::selectDepartment,
        onSelectService = viewModel::selectService,
        onSelectDate = viewModel::selectDate,
        onSelectProviderFilter = viewModel::selectProviderFilter,
        onSelectSlot = viewModel::selectSlot,
        onRefreshSlots = viewModel::refreshAvailability,
        onPatientNotesChange = viewModel::updatePatientNotes,
        onSubmitBooking = viewModel::submitBooking,
        onOpenAppointmentDetails = onAppointmentBookedOpenDetails,
        onViewMyAppointments = onViewMyAppointments,
        onBookAnother = viewModel::startAnotherBooking,
    )
}

@Composable
fun BookAppointmentContent(
    state: BookAppointmentUiState,
    onNavigateBack: () -> Unit,
    onRetryInitial: () -> Unit,
    onSelectFacility: (Facility) -> Unit,
    onSelectDepartment: (Department) -> Unit,
    onSelectService: (MedicalService) -> Unit,
    onSelectDate: (LocalDate) -> Unit,
    onSelectProviderFilter: (String?) -> Unit,
    onSelectSlot: (AvailableSlot) -> Unit,
    onRefreshSlots: () -> Unit,
    onPatientNotesChange: (String) -> Unit,
    onSubmitBooking: () -> Unit,
    onOpenAppointmentDetails: (String) -> Unit,
    onViewMyAppointments: () -> Unit,
    onBookAnother: () -> Unit,
) {
    Scaffold(
        topBar = {
            GondarTopBar(
                title = "Book Appointment",
                onNavigateBack = onNavigateBack,
            )
        },
    ) { padding ->
        val booked = state.bookedAppointment
        if (booked != null) {
            BookingSuccessContent(
                appointment = booked,
                onOpenDetails = { onOpenAppointmentDetails(booked.id) },
                onViewMyAppointments = onViewMyAppointments,
                onBookAnother = onBookAnother,
                modifier = Modifier.padding(padding),
            )
            return@Scaffold
        }

        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            if (state.isInitialLoading) {
                LoadingStateBox("Loading clinics and services...")
                return@Column
            }

            if (state.facilities.isEmpty() && !state.errorMessage.isNullOrBlank()) {
                ErrorStateBox(
                    title = "Unable to load clinic catalog",
                    message = state.errorMessage,
                    onRetry = onRetryInitial,
                )
                return@Column
            }

            // Step 1: Facility
            SectionStepHeader(number = "1", title = "Select Health Facility")
            ClinicDropdownSelector(
                label = "Health Facility",
                selectedText = state.selectedFacility?.facilityName ?: "Choose a clinic in Gondar",
                items = state.facilities,
                itemLabel = { it.facilityName },
                itemSubtitle = { it.address },
                onSelect = onSelectFacility,
                enabled = !state.isSubmitting,
            )

            // Step 2: Department
            if (state.selectedFacility != null) {
                SectionStepHeader(number = "2", title = "Select Department")
                if (state.isDepartmentsLoading) {
                    LoadingStateBox("Loading departments...")
                } else if (state.departments.isEmpty()) {
                    EmptyStateBox(
                        title = "No Active Departments",
                        message = "This facility has no active departments available for booking.",
                    )
                } else {
                    ClinicDropdownSelector(
                        label = "Department",
                        selectedText = state.selectedDepartment?.departmentName ?: "Choose a department",
                        items = state.departments,
                        itemLabel = { it.departmentName },
                        itemSubtitle = { it.description ?: "Clinic department" },
                        onSelect = onSelectDepartment,
                        enabled = !state.isSubmitting,
                    )
                }
            }

            // Step 3: Service
            if (state.selectedDepartment != null) {
                SectionStepHeader(number = "3", title = "Select Medical Service")
                if (state.isServicesLoading) {
                    LoadingStateBox("Loading services...")
                } else if (state.services.isEmpty()) {
                    EmptyStateBox(
                        title = "No Active Services",
                        message = "No active medical services found in this department.",
                    )
                } else {
                    ClinicDropdownSelector(
                        label = "Medical Service",
                        selectedText = state.selectedService?.serviceName ?: "Choose a service",
                        items = state.services,
                        itemLabel = { it.serviceName },
                        itemSubtitle = { "${it.serviceType.name} · ~${it.averageConsultationMinutes.toInt()} min" },
                        onSelect = onSelectService,
                        enabled = !state.isSubmitting,
                    )
                }
            }

            // Emergency guard notice
            val emergencyNotice = state.emergencyNotice
            if (state.isEmergencyServiceSelected || !emergencyNotice.isNullOrBlank()) {
                EmergencyBlockedCard(
                    message = emergencyNotice
                        ?: "Emergency services require immediate in-person triage and cannot be scheduled as future appointments.",
                )
            }

            // Step 4: Date & Open Live Slots
            val selectedService = state.selectedService
            if (selectedService != null && !state.isEmergencyServiceSelected) {
                SectionStepHeader(number = "4", title = "Choose Date & Time Slot (EAT)")
                ClinicDateSelectorRow(
                    selectedDate = state.selectedDate,
                    onSelectDate = onSelectDate,
                )

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "Live Open Slots",
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold,
                    )
                    IconButton(
                        onClick = onRefreshSlots,
                        enabled = !state.isSlotsLoading && !state.isSubmitting,
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.Refresh,
                            contentDescription = "Refresh available slots",
                        )
                    }
                }

                when {
                    state.isSlotsLoading -> LoadingStateBox("Checking real-time provider availability...")
                    !state.slotErrorMessage.isNullOrBlank() -> ErrorStateBox(
                        title = "Availability lookup issue",
                        message = state.slotErrorMessage,
                        onRetry = onRefreshSlots,
                    )
                    state.availableSlots.isEmpty() -> EmptyStateBox(
                        title = "No Open Slots Found",
                        message = "No remaining appointments are open for this date in Addis Ababa time. Try another day.",
                    )
                    else -> SlotPickerSection(
                        slots = state.availableSlots,
                        selectedProviderId = state.selectedProviderFilterId,
                        selectedSlot = state.selectedSlot,
                        onSelectProviderFilter = onSelectProviderFilter,
                        onSelectSlot = onSelectSlot,
                    )
                }
            }

            // Step 5: Notes & Confirm Summary
            val slot = state.selectedSlot
            if (selectedService != null && !state.isEmergencyServiceSelected && slot != null) {
                SectionStepHeader(number = "5", title = "Review & Confirm")

                OutlinedTextField(
                    value = state.patientNotes,
                    onValueChange = onPatientNotesChange,
                    label = { Text("Visit Notes (Optional)") },
                    placeholder = { Text("Symptoms, referral details, or special needs...") },
                    supportingText = { Text("${state.patientNotes.length}/500 characters") },
                    minLines = 2,
                    maxLines = 4,
                    enabled = !state.isSubmitting,
                    modifier = Modifier.fillMaxWidth(),
                )

                BookingReviewCard(
                    facility = state.selectedFacility!!,
                    department = state.selectedDepartment!!,
                    service = selectedService,
                    slot = slot,
                )

                if (!state.errorMessage.isNullOrBlank()) {
                    ErrorStateBox(
                        title = "Could not complete booking",
                        message = state.errorMessage,
                    )
                }

                PrimaryActionButton(
                    text = if (state.isSubmitting) "Booking Appointment..." else "Confirm Appointment",
                    enabled = state.canSubmit,
                    onClick = onSubmitBooking,
                )
            } else if (!state.errorMessage.isNullOrBlank()) {
                ErrorStateBox(
                    title = "Booking Notice",
                    message = state.errorMessage,
                )
            }
        }
    }
}

@Composable
private fun SectionStepHeader(number: String, title: String) {
    Text(
        text = "$number. $title",
        style = MaterialTheme.typography.titleMedium,
        fontWeight = FontWeight.SemiBold,
        color = MaterialTheme.colorScheme.primary,
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun <T> ClinicDropdownSelector(
    label: String,
    selectedText: String,
    items: List<T>,
    itemLabel: (T) -> String,
    itemSubtitle: (T) -> String,
    onSelect: (T) -> Unit,
    enabled: Boolean,
) {
    var expanded by remember { mutableStateOf(false) }

    ExposedDropdownMenuBox(
        expanded = expanded,
        onExpandedChange = { if (enabled) expanded = !expanded },
    ) {
        OutlinedTextField(
            value = selectedText,
            onValueChange = {},
            readOnly = true,
            enabled = enabled,
            label = { Text(label) },
            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
            modifier = Modifier
                .menuAnchor(MenuAnchorType.PrimaryNotEditable)
                .fillMaxWidth(),
        )
        ExposedDropdownMenu(
            expanded = expanded,
            onDismissRequest = { expanded = false },
        ) {
            items.forEach { item ->
                DropdownMenuItem(
                    text = {
                        Column {
                            Text(
                                text = itemLabel(item),
                                style = MaterialTheme.typography.bodyLarge,
                                fontWeight = FontWeight.Medium,
                            )
                            Text(
                                text = itemSubtitle(item),
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    },
                    onClick = {
                        expanded = false
                        onSelect(item)
                    },
                )
            }
        }
    }
}

@Composable
private fun EmergencyBlockedCard(message: String) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.errorContainer,
            contentColor = MaterialTheme.colorScheme.onErrorContainer,
        ),
    ) {
        Row(
            modifier = Modifier.padding(16.dp),
            verticalAlignment = Alignment.Top,
        ) {
            Icon(
                imageVector = Icons.Outlined.WarningAmber,
                contentDescription = null,
                modifier = Modifier.size(22.dp),
            )
            Spacer(modifier = Modifier.width(10.dp))
            Column {
                Text(
                    text = "Emergency Walk-In Only",
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.Bold,
                )
                Spacer(modifier = Modifier.height(4.dp))
                Text(
                    text = message,
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
        }
    }
}

@Composable
private fun BookingReviewCard(
    facility: Facility,
    department: Department,
    service: MedicalService,
    slot: AvailableSlot,
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(
                text = "Appointment Summary",
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.Bold,
            )
            HorizontalDivider()
            SummaryRow("Facility", facility.facilityName)
            SummaryRow("Department", department.departmentName)
            SummaryRow("Service", service.serviceName)
            SummaryRow("Provider", slot.providerName)
            SummaryRow(
                "Clinic Time",
                DateTimeFormatterUtil.formatInstantToClinicTime(slot.startAtClinic) + " (EAT)",
            )
            SummaryRow("Duration", "${slot.slotDurationMinutes} minutes")
        }
    }
}

@Composable
private fun SummaryRow(label: String, value: String) {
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
private fun BookingSuccessContent(
    appointment: Appointment,
    onOpenDetails: () -> Unit,
    onViewMyAppointments: () -> Unit,
    onBookAnother: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Spacer(modifier = Modifier.height(8.dp))
        Icon(
            imageVector = Icons.Outlined.CheckCircle,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.primary,
            modifier = Modifier.size(60.dp),
        )
        Text(
            text = "Appointment Booked!",
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.Bold,
        )
        Text(
            text = "Reference: ${appointment.referenceNumber}",
            style = MaterialTheme.typography.titleMedium,
            color = MaterialTheme.colorScheme.primary,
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
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = appointment.serviceName,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold,
                    )
                    AppointmentStatusBadge(status = appointment.status)
                }
                HorizontalDivider()
                SummaryRow("Facility", appointment.facilityName)
                SummaryRow("Department", appointment.departmentName)
                SummaryRow("Provider", appointment.providerName)
                SummaryRow(
                    "Scheduled",
                    "${DateTimeFormatterUtil.formatInstantToClinicTime(appointment.scheduledAtClinic)} (EAT)",
                )
                if (!appointment.patientNotes.isNullOrBlank()) {
                    SummaryRow("Notes", appointment.patientNotes)
                }
            }
        }

        PrimaryActionButton(
            text = "View Appointment Details",
            onClick = onOpenDetails,
        )
        OutlinedButton(
            onClick = onViewMyAppointments,
            modifier = Modifier
                .fillMaxWidth()
                .height(48.dp),
            shape = MaterialTheme.shapes.medium,
        ) {
            Text("Go to My Appointments")
        }
        OutlinedButton(
            onClick = onBookAnother,
            modifier = Modifier
                .fillMaxWidth()
                .height(48.dp),
            shape = MaterialTheme.shapes.medium,
        ) {
            Text("Book Another Appointment")
        }
    }
}
