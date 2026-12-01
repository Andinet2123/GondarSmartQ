package com.gondarsmartq.patient.features.profile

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
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gondarsmartq.patient.core.common.DateTimeFormatterUtil
import com.gondarsmartq.patient.core.ui.components.EmptyStateBox
import com.gondarsmartq.patient.core.ui.components.FoundationNoticeBanner
import com.gondarsmartq.patient.core.ui.components.GondarTopBar

@Composable
fun ProfilePlaceholderScreen(
    onNavigateBack: () -> Unit,
    onLoggedOut: () -> Unit = {},
    viewModel: ProfileViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    ProfilePlaceholderContent(
        state = state,
        onUrlInputChange = viewModel::onServerUrlInputChange,
        onApplyUrl = viewModel::applyDebugServerUrl,
        onResetUrl = viewModel::resetDebugServerUrl,
        onLogout = { viewModel.logout(onLoggedOut) },
        onNavigateBack = onNavigateBack,
    )
}

@Composable
fun ProfilePlaceholderContent(
    state: ProfileUiState,
    onUrlInputChange: (String) -> Unit,
    onApplyUrl: () -> Unit,
    onResetUrl: () -> Unit,
    onLogout: () -> Unit = {},
    onNavigateBack: () -> Unit,
) {
    var confirmLogoutOpen by remember { mutableStateOf(false) }

    if (confirmLogoutOpen) {
        AlertDialog(
            onDismissRequest = { confirmLogoutOpen = false },
            title = { Text("Sign Out of GondarSmartQ?") },
            text = { Text("Your active refresh session will be revoked on the server and cleared from this device.") },
            confirmButton = {
                TextButton(
                    onClick = {
                        confirmLogoutOpen = false
                        onLogout()
                    },
                ) {
                    Text("Sign Out", color = MaterialTheme.colorScheme.error)
                }
            },
            dismissButton = {
                TextButton(onClick = { confirmLogoutOpen = false }) {
                    Text("Cancel")
                }
            },
        )
    }

    Scaffold(
        topBar = {
            GondarTopBar(title = "Patient Profile & Settings", onNavigateBack = onNavigateBack)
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
            if (state.user != null) {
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
                        Text(
                            text = "Patient Profile",
                            style = MaterialTheme.typography.titleMedium,
                        )
                        ProfileInfoRow("Full Name", state.user.fullName)
                        ProfileInfoRow("Phone", state.user.phoneNumber)
                        ProfileInfoRow("Email", state.user.email ?: "Not set")
                        ProfileInfoRow("Role", state.user.role.name)
                        ProfileInfoRow(
                            "Registered",
                            DateTimeFormatterUtil.formatInstantToClinicTime(state.user.createdAt),
                        )

                        Spacer(modifier = Modifier.height(6.dp))

                        Button(
                            onClick = { confirmLogoutOpen = true },
                            enabled = !state.isLoggingOut,
                            modifier = Modifier
                                .fillMaxWidth()
                                .height(48.dp),
                            shape = MaterialTheme.shapes.medium,
                            colors = ButtonDefaults.buttonColors(
                                containerColor = MaterialTheme.colorScheme.error,
                                contentColor = MaterialTheme.colorScheme.onPrimary,
                            ),
                        ) {
                            if (state.isLoggingOut) {
                                CircularProgressIndicator(
                                    color = MaterialTheme.colorScheme.onPrimary,
                                    modifier = Modifier.size(20.dp),
                                    strokeWidth = 2.dp,
                                )
                            } else {
                                Text("Sign Out")
                            }
                        }
                    }
                }
            } else {
                EmptyStateBox(
                    title = "No Signed-In Patient Session",
                    message = "Sign in to load your patient profile details.",
                )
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
                        text = "Core Backend Endpoint Configuration",
                        style = MaterialTheme.typography.titleMedium,
                    )
                    Text(
                        text = "Active Base URL: ${state.activeServerUrl}",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )

                    if (state.allowDebugOverride) {
                        OutlinedTextField(
                            value = state.serverUrlInput,
                            onValueChange = onUrlInputChange,
                            label = { Text("Debug Server URL (Physical Device / Emulator)") },
                            placeholder = { Text("http://10.0.2.2:8001/") },
                            isError = state.urlError != null,
                            supportingText = state.urlError?.let { msg -> { Text(msg) } },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                            shape = MaterialTheme.shapes.medium,
                        )
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            Button(
                                onClick = onApplyUrl,
                                modifier = Modifier.weight(1f),
                                shape = MaterialTheme.shapes.medium,
                            ) {
                                Text("Save Debug URL")
                            }
                            OutlinedButton(
                                onClick = onResetUrl,
                                modifier = Modifier.weight(1f),
                                shape = MaterialTheme.shapes.medium,
                            ) {
                                Text("Reset Default")
                            }
                        }
                    }

                    if (state.statusMessage != null) {
                        FoundationNoticeBanner(
                            title = "Configuration Updated",
                            message = state.statusMessage,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ProfileInfoRow(label: String, value: String) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Text(
            text = value,
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.Medium,
        )
    }
}
