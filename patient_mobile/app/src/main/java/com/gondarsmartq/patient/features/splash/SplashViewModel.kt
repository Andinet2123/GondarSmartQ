package com.gondarsmartq.patient.features.splash

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gondarsmartq.patient.core.navigation.ScreenRoute
import com.gondarsmartq.patient.domain.models.AuthSessionState
import com.gondarsmartq.patient.domain.repositories.AuthRepository
import com.gondarsmartq.patient.domain.usecases.LogoutPatientUseCase
import com.gondarsmartq.patient.domain.usecases.ObserveOnboardingCompletedUseCase
import com.gondarsmartq.patient.domain.usecases.RestoreSessionUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import javax.inject.Inject

sealed interface SplashUiState {
    data object Loading : SplashUiState
    data class Navigate(val route: String) : SplashUiState
    data class ServerUnavailable(val message: String) : SplashUiState
}

@HiltViewModel
class SplashViewModel @Inject constructor(
    private val restoreSession: RestoreSessionUseCase,
    private val observeOnboardingCompleted: ObserveOnboardingCompletedUseCase,
    private val logoutPatient: LogoutPatientUseCase,
    @Suppress("unused") private val authRepository: AuthRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow<SplashUiState>(SplashUiState.Loading)
    val uiState: StateFlow<SplashUiState> = _uiState.asStateFlow()

    init {
        checkSession()
    }

    fun checkSession() {
        _uiState.value = SplashUiState.Loading
        viewModelScope.launch {
            when (val restored = restoreSession()) {
                is AuthSessionState.Authenticated -> {
                    _uiState.value = SplashUiState.Navigate(ScreenRoute.Home.route)
                }
                is AuthSessionState.Unauthenticated -> {
                    val onboardingDone = runCatching { observeOnboardingCompleted().first() }
                        .getOrDefault(false)
                    val target = if (!onboardingDone && restored.noticeMessage == null) {
                        ScreenRoute.Onboarding.route
                    } else {
                        ScreenRoute.Login.route
                    }
                    _uiState.value = SplashUiState.Navigate(target)
                }
                is AuthSessionState.ServerUnavailable -> {
                    _uiState.value = SplashUiState.ServerUnavailable(restored.message)
                }
                AuthSessionState.Initializing -> Unit
            }
        }
    }

    fun signOutLocallyAndGoToLogin() {
        viewModelScope.launch {
            logoutPatient()
            _uiState.value = SplashUiState.Navigate(ScreenRoute.Login.route)
        }
    }
}
