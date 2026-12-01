package com.gondarsmartq.patient.features.home

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.network.ApiBaseUrlHolder
import com.gondarsmartq.patient.data.models.UserResponse
import com.gondarsmartq.patient.domain.models.AuthSessionState
import com.gondarsmartq.patient.domain.models.HealthStatusSnapshot
import com.gondarsmartq.patient.domain.repositories.AuthRepository
import com.gondarsmartq.patient.domain.usecases.CheckBackendHealthUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

sealed interface BackendConnectivityState {
    data object Idle : BackendConnectivityState
    data object Loading : BackendConnectivityState
    data class Connected(val snapshot: HealthStatusSnapshot) : BackendConnectivityState
    data class Unavailable(val message: String) : BackendConnectivityState
}

data class HomeUiState(
    val activeBaseUrl: String,
    val patient: UserResponse? = null,
    val connectivityState: BackendConnectivityState = BackendConnectivityState.Idle,
)

@HiltViewModel
class HomeViewModel @Inject constructor(
    private val checkBackendHealth: CheckBackendHealthUseCase,
    private val baseUrlHolder: ApiBaseUrlHolder,
    private val authRepository: AuthRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        HomeUiState(
            activeBaseUrl = baseUrlHolder.activeBaseUrl(),
            patient = (authRepository.sessionState.value as? AuthSessionState.Authenticated)?.user,
        ),
    )
    val uiState: StateFlow<HomeUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            authRepository.sessionState.collect { session ->
                _uiState.update {
                    it.copy(
                        patient = (session as? AuthSessionState.Authenticated)?.user,
                        activeBaseUrl = baseUrlHolder.activeBaseUrl(),
                    )
                }
            }
        }
    }

    fun pingBackendHealth() {
        _uiState.update {
            it.copy(
                activeBaseUrl = baseUrlHolder.activeBaseUrl(),
                connectivityState = BackendConnectivityState.Loading,
            )
        }
        viewModelScope.launch {
            val nextState = when (val result = checkBackendHealth()) {
                is AppResult.Success -> BackendConnectivityState.Connected(result.data)
                is AppResult.Error -> BackendConnectivityState.Unavailable(result.error.userMessage)
            }
            _uiState.update { it.copy(connectivityState = nextState) }
        }
    }
}
