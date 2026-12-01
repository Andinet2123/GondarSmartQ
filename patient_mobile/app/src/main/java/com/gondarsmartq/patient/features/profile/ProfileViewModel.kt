package com.gondarsmartq.patient.features.profile

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gondarsmartq.patient.BuildConfig
import com.gondarsmartq.patient.core.network.ApiBaseUrlHolder
import com.gondarsmartq.patient.core.network.NetworkConfig
import com.gondarsmartq.patient.data.models.UserResponse
import com.gondarsmartq.patient.domain.models.AuthSessionState
import com.gondarsmartq.patient.domain.repositories.AuthRepository
import com.gondarsmartq.patient.domain.repositories.PreferencesRepository
import com.gondarsmartq.patient.domain.usecases.LogoutPatientUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class ProfileUiState(
    val user: UserResponse? = null,
    val isLoggingOut: Boolean = false,
    val serverUrlInput: String = "",
    val activeServerUrl: String = BuildConfig.API_BASE_URL,
    val allowDebugOverride: Boolean = BuildConfig.ALLOW_USER_SERVER_OVERRIDE,
    val urlError: String? = null,
    val statusMessage: String? = null,
)

@HiltViewModel
class ProfileViewModel @Inject constructor(
    private val preferencesRepository: PreferencesRepository,
    private val baseUrlHolder: ApiBaseUrlHolder,
    private val authRepository: AuthRepository,
    private val logoutPatient: LogoutPatientUseCase,
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        ProfileUiState(
            user = (authRepository.sessionState.value as? AuthSessionState.Authenticated)?.user,
            serverUrlInput = baseUrlHolder.activeBaseUrl(),
            activeServerUrl = baseUrlHolder.activeBaseUrl(),
        ),
    )
    val uiState: StateFlow<ProfileUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            authRepository.sessionState.collect { session ->
                _uiState.update {
                    it.copy(user = (session as? AuthSessionState.Authenticated)?.user)
                }
            }
        }
    }

    fun onServerUrlInputChange(value: String) {
        _uiState.update { it.copy(serverUrlInput = value, urlError = null, statusMessage = null) }
    }

    fun applyDebugServerUrl() {
        if (!BuildConfig.ALLOW_USER_SERVER_OVERRIDE) return
        val candidate = _uiState.value.serverUrlInput.trim()
        if (!NetworkConfig.isValidBaseUrl(candidate)) {
            _uiState.update {
                it.copy(
                    urlError = "Enter a valid http:// or https:// base URL (e.g. http://10.0.2.2:8001/).",
                    statusMessage = null,
                )
            }
            return
        }
        val normalized = NetworkConfig.normalizeBaseUrl(candidate)
        viewModelScope.launch {
            preferencesRepository.saveDebugServerBaseUrl(normalized)
            _uiState.update {
                it.copy(
                    serverUrlInput = normalized,
                    activeServerUrl = normalized,
                    urlError = null,
                    statusMessage = "Debug Core Backend URL updated to $normalized",
                )
            }
        }
    }

    fun resetDebugServerUrl() {
        if (!BuildConfig.ALLOW_USER_SERVER_OVERRIDE) return
        viewModelScope.launch {
            preferencesRepository.saveDebugServerBaseUrl(null)
            _uiState.update {
                it.copy(
                    serverUrlInput = BuildConfig.API_BASE_URL,
                    activeServerUrl = BuildConfig.API_BASE_URL,
                    urlError = null,
                    statusMessage = "Reset to default BuildConfig URL: ${BuildConfig.API_BASE_URL}",
                )
            }
        }
    }

    fun logout(onLoggedOut: () -> Unit) {
        if (_uiState.value.isLoggingOut) return
        _uiState.update { it.copy(isLoggingOut = true) }
        viewModelScope.launch {
            logoutPatient()
            _uiState.update { it.copy(isLoggingOut = false) }
            onLoggedOut()
        }
    }
}
