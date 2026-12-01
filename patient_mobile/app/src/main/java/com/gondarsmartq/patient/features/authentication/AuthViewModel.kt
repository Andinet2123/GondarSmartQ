package com.gondarsmartq.patient.features.authentication

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.gondarsmartq.patient.core.common.AppError
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.common.InputValidators
import com.gondarsmartq.patient.domain.models.AuthSessionState
import com.gondarsmartq.patient.domain.repositories.AuthRepository
import com.gondarsmartq.patient.domain.usecases.LoginPatientUseCase
import com.gondarsmartq.patient.domain.usecases.RegisterPatientUseCase
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class LoginUiState(
    val identifier: String = "",
    val password: String = "",
    val passwordVisible: Boolean = false,
    val isLoading: Boolean = false,
    val identifierError: String? = null,
    val passwordError: String? = null,
    val submitError: String? = null,
    val sessionNoticeMessage: String? = null,
)

data class RegisterUiState(
    val fullName: String = "",
    val phoneNumber: String = "",
    val email: String = "",
    val password: String = "",
    val passwordConfirm: String = "",
    val passwordVisible: Boolean = false,
    val isLoading: Boolean = false,
    val fullNameError: String? = null,
    val phoneError: String? = null,
    val emailError: String? = null,
    val passwordError: String? = null,
    val passwordConfirmError: String? = null,
    val submitError: String? = null,
)

@HiltViewModel
class AuthViewModel @Inject constructor(
    private val loginPatient: LoginPatientUseCase,
    private val registerPatient: RegisterPatientUseCase,
    private val authRepository: AuthRepository,
) : ViewModel() {

    private val _loginState = MutableStateFlow(LoginUiState())
    val loginState: StateFlow<LoginUiState> = _loginState.asStateFlow()

    private val _registerState = MutableStateFlow(RegisterUiState())
    val registerState: StateFlow<RegisterUiState> = _registerState.asStateFlow()

    init {
        viewModelScope.launch {
            authRepository.pendingLoginIdentifier.collect { prefillId ->
                if (!prefillId.isNullOrBlank() && _loginState.value.identifier.isBlank()) {
                    _loginState.update { it.copy(identifier = prefillId) }
                }
            }
        }
        viewModelScope.launch {
            authRepository.sessionState.collect { session ->
                if (session is AuthSessionState.Unauthenticated && !session.noticeMessage.isNullOrBlank()) {
                    _loginState.update { it.copy(sessionNoticeMessage = session.noticeMessage) }
                }
            }
        }
    }

    fun onLoginIdentifierChange(value: String) {
        _loginState.update {
            it.copy(identifier = value, identifierError = null, submitError = null)
        }
    }

    fun onLoginPasswordChange(value: String) {
        _loginState.update {
            it.copy(password = value, passwordError = null, submitError = null)
        }
    }

    fun toggleLoginPasswordVisibility() {
        _loginState.update { it.copy(passwordVisible = !it.passwordVisible) }
    }

    fun submitLogin(onAuthenticated: () -> Unit) {
        val current = _loginState.value
        if (current.isLoading) return

        val idError = InputValidators.validateLoginIdentifier(current.identifier)
        val pwError = InputValidators.validateLoginPassword(current.password)

        if (idError != null || pwError != null) {
            _loginState.update {
                it.copy(identifierError = idError, passwordError = pwError, submitError = null)
            }
            return
        }

        _loginState.update { it.copy(isLoading = true, submitError = null) }
        viewModelScope.launch {
            when (val result = loginPatient(current.identifier, current.password)) {
                is AppResult.Success -> {
                    _loginState.update {
                        it.copy(
                            isLoading = false,
                            password = "",
                            submitError = null,
                            sessionNoticeMessage = null,
                        )
                    }
                    authRepository.consumeSessionNotice()
                    authRepository.clearPendingLoginIdentifier()
                    onAuthenticated()
                }
                is AppResult.Error -> {
                    _loginState.update {
                        it.copy(
                            isLoading = false,
                            submitError = result.error.userMessage,
                        )
                    }
                }
            }
        }
    }

    fun onRegisterFullNameChange(value: String) {
        _registerState.update {
            it.copy(fullName = value, fullNameError = null, submitError = null)
        }
    }

    fun onRegisterPhoneChange(value: String) {
        _registerState.update {
            it.copy(phoneNumber = value, phoneError = null, submitError = null)
        }
    }

    fun onRegisterEmailChange(value: String) {
        _registerState.update {
            it.copy(email = value, emailError = null, submitError = null)
        }
    }

    fun onRegisterPasswordChange(value: String) {
        _registerState.update {
            it.copy(password = value, passwordError = null, submitError = null)
        }
    }

    fun onRegisterPasswordConfirmChange(value: String) {
        _registerState.update {
            it.copy(passwordConfirm = value, passwordConfirmError = null, submitError = null)
        }
    }

    fun toggleRegisterPasswordVisibility() {
        _registerState.update { it.copy(passwordVisible = !it.passwordVisible) }
    }

    fun submitRegister(onRegistered: () -> Unit) {
        val current = _registerState.value
        if (current.isLoading) return

        val nameErr = InputValidators.validateFullName(current.fullName)
        val phoneErr = InputValidators.validatePhoneNumber(current.phoneNumber)
        val emailErr = InputValidators.validateOptionalEmail(current.email)
        val pwErr = InputValidators.validatePassword(current.password)
        val confirmErr = InputValidators.validatePasswordConfirm(current.password, current.passwordConfirm)

        if (listOf(nameErr, phoneErr, emailErr, pwErr, confirmErr).any { it != null }) {
            _registerState.update {
                it.copy(
                    fullNameError = nameErr,
                    phoneError = phoneErr,
                    emailError = emailErr,
                    passwordError = pwErr,
                    passwordConfirmError = confirmErr,
                    submitError = null,
                )
            }
            return
        }

        _registerState.update { it.copy(isLoading = true, submitError = null) }
        viewModelScope.launch {
            val result = registerPatient(
                fullName = current.fullName,
                phoneNumber = current.phoneNumber,
                email = current.email.ifBlank { null },
                password = current.password,
                passwordConfirm = current.passwordConfirm,
            )
            when (result) {
                is AppResult.Success -> {
                    _registerState.update {
                        it.copy(
                            isLoading = false,
                            password = "",
                            passwordConfirm = "",
                            submitError = null,
                        )
                    }
                    onRegistered()
                }
                is AppResult.Error -> {
                    applyRegisterServerError(result.error)
                }
            }
        }
    }

    private fun applyRegisterServerError(error: AppError) {
        if (error is AppError.HttpError && error.fieldErrors.isNotEmpty()) {
            var nameErr: String? = null
            var phoneErr: String? = null
            var emailErr: String? = null
            var pwErr: String? = null
            var confirmErr: String? = null

            error.fieldErrors.forEach { msg ->
                when {
                    msg.startsWith("full_name:") -> nameErr = msg.substringAfter(":").trim()
                    msg.startsWith("phone_number:") -> phoneErr = msg.substringAfter(":").trim()
                    msg.startsWith("email:") -> emailErr = msg.substringAfter(":").trim()
                    msg.startsWith("password:") -> pwErr = msg.substringAfter(":").trim()
                    msg.startsWith("password_confirm:") -> confirmErr = msg.substringAfter(":").trim()
                }
            }

            _registerState.update {
                it.copy(
                    isLoading = false,
                    fullNameError = nameErr,
                    phoneError = phoneErr,
                    emailError = emailErr,
                    passwordError = pwErr,
                    passwordConfirmError = confirmErr,
                    submitError = error.userMessage,
                )
            }
        } else {
            _registerState.update {
                it.copy(
                    isLoading = false,
                    submitError = error.userMessage,
                )
            }
        }
    }
}
