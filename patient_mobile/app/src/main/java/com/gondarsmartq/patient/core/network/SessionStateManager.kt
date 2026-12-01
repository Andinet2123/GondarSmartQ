package com.gondarsmartq.patient.core.network

import com.gondarsmartq.patient.domain.models.AuthSessionState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Single source of truth for reactive patient session state across ViewModels, Navigation,
 * and TokenAuthenticator without creating circular Hilt dependencies with AuthRepository.
 */
@Singleton
class SessionStateManager @Inject constructor() {
    private val _sessionState = MutableStateFlow<AuthSessionState>(AuthSessionState.Initializing)
    val sessionState: StateFlow<AuthSessionState> = _sessionState.asStateFlow()

    private val _pendingLoginIdentifier = MutableStateFlow<String?>(null)
    val pendingLoginIdentifier: StateFlow<String?> = _pendingLoginIdentifier.asStateFlow()

    fun updateState(state: AuthSessionState) {
        _sessionState.value = state
    }

    fun setPendingLoginIdentifier(identifier: String?) {
        _pendingLoginIdentifier.value = identifier
    }

    fun consumeNotice() {
        val current = _sessionState.value
        if (current is AuthSessionState.Unauthenticated && current.noticeMessage != null) {
            _sessionState.value = AuthSessionState.Unauthenticated(noticeMessage = null)
        }
    }
}
