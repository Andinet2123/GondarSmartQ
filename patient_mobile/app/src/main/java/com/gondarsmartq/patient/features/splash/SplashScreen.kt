package com.gondarsmartq.patient.features.splash

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.LocalHospital
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.gondarsmartq.patient.core.ui.components.ErrorStateBox

@Composable
fun SplashScreen(
    onNavigateNext: (String) -> Unit,
    viewModel: SplashViewModel = hiltViewModel(),
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    LaunchedEffect(uiState) {
        val nav = uiState as? SplashUiState.Navigate ?: return@LaunchedEffect
        onNavigateNext(nav.route)
    }

    SplashContent(
        uiState = uiState,
        onRetryConnection = viewModel::checkSession,
        onSwitchAccount = viewModel::signOutLocallyAndGoToLogin,
    )
}

@Composable
fun SplashContent(
    uiState: SplashUiState = SplashUiState.Loading,
    onRetryConnection: () -> Unit = {},
    onSwitchAccount: () -> Unit = {},
) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Surface(
            color = MaterialTheme.colorScheme.primary,
            shape = RoundedCornerShape(24.dp),
        ) {
            Icon(
                imageVector = Icons.Outlined.LocalHospital,
                contentDescription = "GondarSmartQ logo",
                tint = MaterialTheme.colorScheme.onPrimary,
                modifier = Modifier
                    .padding(22.dp)
                    .size(52.dp),
            )
        }
        Spacer(modifier = Modifier.height(20.dp))
        Text(
            text = "GondarSmartQ",
            style = MaterialTheme.typography.headlineLarge,
            color = MaterialTheme.colorScheme.primary,
        )
        Spacer(modifier = Modifier.height(8.dp))
        Text(
            text = "Clinic Queue & Appointment Companion\nfor Gondar Health Facilities",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
        )
        Spacer(modifier = Modifier.height(28.dp))

        when (uiState) {
            is SplashUiState.Loading,
            is SplashUiState.Navigate -> {
                CircularProgressIndicator(
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(30.dp),
                    strokeWidth = 3.dp,
                )
                Spacer(modifier = Modifier.height(12.dp))
                Text(
                    text = "Verifying patient session...",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            is SplashUiState.ServerUnavailable -> {
                ErrorStateBox(
                    title = "Cannot Reach Core Backend",
                    message = "${uiState.message} Your local encrypted session has been preserved.",
                    onRetry = onRetryConnection,
                )
                Spacer(modifier = Modifier.height(12.dp))
                OutlinedButton(
                    onClick = onSwitchAccount,
                    modifier = Modifier.fillMaxWidth(),
                    shape = MaterialTheme.shapes.medium,
                ) {
                    Text("Sign Out & Go to Login")
                }
            }
        }
    }
}
