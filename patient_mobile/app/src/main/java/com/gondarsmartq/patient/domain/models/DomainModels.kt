package com.gondarsmartq.patient.domain.models

import com.gondarsmartq.patient.data.models.UserResponse

enum class PatientFeatureStatus(val label: String) {
    FOUNDATION("Phase 4.1 Foundation"),
    ACTIVE("Active"),
    PHASE_4_3("Planned: Phase 4.3"),
    PHASE_4_4("Planned: Phase 4.4"),
}

data class HealthStatusSnapshot(
    val isConnected: Boolean,
    val databaseStatus: String,
    val environment: String,
    val version: String,
)

/**
 * Authoritative patient authentication state observed across navigation, Splash, Home, and Profile.
 * Only holds PATIENT role accounts; privileged roles are rejected immediately.
 */
sealed interface AuthSessionState {
    data object Initializing : AuthSessionState
    data class Authenticated(val user: UserResponse) : AuthSessionState
    data class Unauthenticated(val noticeMessage: String? = null) : AuthSessionState
    data class ServerUnavailable(val message: String) : AuthSessionState
}

data class LogoutResult(
    val serverSessionRevoked: Boolean,
    val noticeMessage: String,
)
