package com.gondarsmartq.patient.features.home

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
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowRight
import androidx.compose.material.icons.outlined.AccessTime
import androidx.compose.material.icons.outlined.CalendarMonth
import androidx.compose.material.icons.outlined.EventAvailable
import androidx.compose.material.icons.outlined.FormatListNumbered
import androidx.compose.material.icons.outlined.LocalHospital
import androidx.compose.material.icons.outlined.NotificationsNone
import androidx.compose.material.icons.outlined.PersonOutline
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gondarsmartq.patient.core.navigation.ScreenRoute
import com.gondarsmartq.patient.core.ui.components.EmptyStateBox
import com.gondarsmartq.patient.core.ui.components.ErrorStateBox
import com.gondarsmartq.patient.core.ui.components.GondarTopBar
import com.gondarsmartq.patient.core.ui.components.LoadingStateBox

private data class HomeModuleItem(
    val title: String,
    val subtitle: String,
    val phaseTag: String,
    val icon: ImageVector,
    val route: String,
)

@Composable
fun HomeScreen(
    onNavigateToDestination: (String) -> Unit,
    viewModel: HomeViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    HomeContent(
        state = state,
        onPingHealth = viewModel::pingBackendHealth,
        onNavigateToDestination = onNavigateToDestination,
    )
}

@Composable
fun HomeContent(
    state: HomeUiState,
    onPingHealth: () -> Unit,
    onNavigateToDestination: (String) -> Unit,
) {
    val modules = listOf(
        HomeModuleItem(
            title = "Find a Clinic",
            subtitle = "Search registered Gondar health facilities, departments & medical services.",
            phaseTag = "Active · Phase 4.3",
            icon = Icons.Outlined.LocalHospital,
            route = ScreenRoute.Clinics.route,
        ),
        HomeModuleItem(
            title = "Book Appointment",
            subtitle = "Choose clinic department, doctor availability slot & confirm booking.",
            phaseTag = "Active · Phase 4.4",
            icon = Icons.Outlined.CalendarMonth,
            route = ScreenRoute.BookAppointment.createRoute(),
        ),
        HomeModuleItem(
            title = "My Appointments",
            subtitle = "View upcoming appointments, cancel, reschedule, or check in.",
            phaseTag = "Active · Phase 4.4",
            icon = Icons.Outlined.EventAvailable,
            route = ScreenRoute.Appointments.route,
        ),
        HomeModuleItem(
            title = "My Queue",
            subtitle = "Track active queue ticket number & position ahead.",
            phaseTag = "Placeholder · Phase 4.3",
            icon = Icons.Outlined.FormatListNumbered,
            route = ScreenRoute.QueueStatus.route,
        ),
        HomeModuleItem(
            title = "Waiting-Time Estimate",
            subtitle = "AI waiting-time prediction retrieved safely from Core Backend.",
            phaseTag = "Placeholder · Phase 4.4",
            icon = Icons.Outlined.AccessTime,
            route = ScreenRoute.WaitTimeEstimate.route,
        ),
        HomeModuleItem(
            title = "Notifications",
            subtitle = "SMS fallback delivery history & notification consent controls.",
            phaseTag = "Placeholder · Phase 4.4",
            icon = Icons.Outlined.NotificationsNone,
            route = ScreenRoute.Notifications.route,
        ),
        HomeModuleItem(
            title = "Profile",
            subtitle = "View your patient profile, Core Backend settings & sign out.",
            phaseTag = "Active · Phase 4.2",
            icon = Icons.Outlined.PersonOutline,
            route = ScreenRoute.Profile.route,
        ),
    )

    Scaffold(
        topBar = {
            GondarTopBar(
                title = "GondarSmartQ",
                actions = {
                    TextButton(onClick = { onNavigateToDestination(ScreenRoute.Profile.route) }) {
                        Text("Profile")
                    }
                },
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
            if (state.patient != null) {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = MaterialTheme.shapes.medium,
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.primaryContainer,
                        contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
                    ),
                ) {
                    Column(
                        modifier = Modifier.padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Text(
                            text = "Welcome, ${state.patient.fullName}",
                            style = MaterialTheme.typography.titleLarge,
                        )
                        Text(
                            text = "${state.patient.phoneNumber} · Patient Account Active",
                            style = MaterialTheme.typography.bodyMedium,
                        )
                    }
                }
            }

            // Live Core Backend Health Check Card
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
                        text = "Core Backend Connection",
                        style = MaterialTheme.typography.titleMedium,
                    )
                    Text(
                        text = "Configured URL: ${state.activeBaseUrl}",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )

                    when (val conn = state.connectivityState) {
                        BackendConnectivityState.Idle -> {
                            EmptyStateBox(
                                title = "Connection Not Checked",
                                message = "Tap Check API Health to ping GET /api/v1/health on Core Backend.",
                            )
                        }

                        BackendConnectivityState.Loading -> {
                            LoadingStateBox(message = "Checking Core Backend health...")
                        }

                        is BackendConnectivityState.Connected -> {
                            Surface(
                                color = MaterialTheme.colorScheme.primaryContainer,
                                shape = MaterialTheme.shapes.small,
                                modifier = Modifier.fillMaxWidth(),
                            ) {
                                Text(
                                    text = "Connected · DB: ${conn.snapshot.databaseStatus} · v${conn.snapshot.version} (${conn.snapshot.environment})",
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                                    modifier = Modifier.padding(12.dp),
                                )
                            }
                        }

                        is BackendConnectivityState.Unavailable -> {
                            ErrorStateBox(
                                title = "Core Backend Unreachable",
                                message = conn.message,
                                onRetry = onPingHealth,
                            )
                        }
                    }

                    OutlinedButton(
                        onClick = onPingHealth,
                        modifier = Modifier.fillMaxWidth(),
                        shape = MaterialTheme.shapes.medium,
                    ) {
                        Text("Check API Health")
                    }
                }
            }

            Text(
                text = "Patient Modules",
                style = MaterialTheme.typography.titleLarge,
            )

            modules.forEach { item ->
                HomeModulePlaceholderCard(
                    item = item,
                    onClick = { onNavigateToDestination(item.route) },
                )
            }

            Spacer(modifier = Modifier.height(8.dp))
        }
    }
}

@Composable
private fun HomeModulePlaceholderCard(
    item: HomeModuleItem,
    onClick: () -> Unit,
) {
    Card(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth(),
        shape = MaterialTheme.shapes.medium,
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(14.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Surface(
                color = MaterialTheme.colorScheme.primaryContainer,
                shape = MaterialTheme.shapes.small,
            ) {
                Icon(
                    imageVector = item.icon,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onPrimaryContainer,
                    modifier = Modifier
                        .padding(10.dp)
                        .size(22.dp),
                )
            }
            Spacer(modifier = Modifier.width(12.dp))
            Column(modifier = Modifier.weight(1f)) {
                Text(text = item.title, style = MaterialTheme.typography.titleMedium)
                Spacer(modifier = Modifier.height(2.dp))
                Text(
                    text = item.subtitle,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(modifier = Modifier.height(6.dp))
                Surface(
                    color = MaterialTheme.colorScheme.secondaryContainer,
                    shape = MaterialTheme.shapes.small,
                ) {
                    Text(
                        text = item.phaseTag,
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.Medium,
                        color = MaterialTheme.colorScheme.onSecondaryContainer,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                    )
                }
            }
            Spacer(modifier = Modifier.width(8.dp))
            Icon(
                imageVector = Icons.AutoMirrored.Outlined.KeyboardArrowRight,
                contentDescription = "Open ${item.title}",
                tint = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}
