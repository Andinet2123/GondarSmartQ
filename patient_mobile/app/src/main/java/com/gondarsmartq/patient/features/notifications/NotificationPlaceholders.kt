package com.gondarsmartq.patient.features.notifications

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.NotificationsNone
import androidx.compose.runtime.Composable
import com.gondarsmartq.patient.core.ui.components.FeatureNotIntegratedScreen

@Composable
fun NotificationsPlaceholderScreen(onNavigateBack: () -> Unit) {
    FeatureNotIntegratedScreen(
        title = "Notifications & SMS Fallback",
        subtitle = "Inspect SMS fallback dispatch history and configure your SMS opt-in and quiet-hours consent.",
        plannedPhaseLabel = "Planned: Phase 4.4",
        backendEndpointContract = "GET /api/v1/notifications/my, GET/PUT /api/v1/notifications/my/preferences",
        icon = Icons.Outlined.NotificationsNone,
        onNavigateBack = onNavigateBack,
    )
}
