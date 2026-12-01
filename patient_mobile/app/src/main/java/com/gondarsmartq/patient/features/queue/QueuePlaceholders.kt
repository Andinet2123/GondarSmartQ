package com.gondarsmartq.patient.features.queue

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AccessTime
import androidx.compose.material.icons.outlined.FormatListNumbered
import androidx.compose.runtime.Composable
import com.gondarsmartq.patient.core.ui.components.FeatureNotIntegratedScreen

@Composable
fun QueueStatusPlaceholderScreen(onNavigateBack: () -> Unit) {
    FeatureNotIntegratedScreen(
        title = "Live Queue Status",
        subtitle = "Check in on clinic arrival and monitor patients ahead in your active queue ticket.",
        plannedPhaseLabel = "Planned: Phase 4.3",
        backendEndpointContract = "POST /api/v1/queue/check-in, GET /api/v1/queue/my, GET /api/v1/queue/my/position",
        icon = Icons.Outlined.FormatListNumbered,
        onNavigateBack = onNavigateBack,
    )
}

@Composable
fun WaitTimeEstimatePlaceholderScreen(onNavigateBack: () -> Unit) {
    FeatureNotIntegratedScreen(
        title = "Waiting-Time Estimate",
        subtitle = "Displays AI predicted waiting minutes returned via Core Backend (never direct to AI Service).",
        plannedPhaseLabel = "Planned: Phase 4.4",
        backendEndpointContract = "GET /api/v1/queue/my/estimate",
        icon = Icons.Outlined.AccessTime,
        onNavigateBack = onNavigateBack,
    )
}
