package com.gondarsmartq.patient.domain.usecases

import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.data.models.UserResponse
import com.gondarsmartq.patient.domain.models.AuthSessionState
import com.gondarsmartq.patient.domain.models.HealthStatusSnapshot
import com.gondarsmartq.patient.domain.models.LogoutResult
import com.gondarsmartq.patient.domain.repositories.AuthRepository
import com.gondarsmartq.patient.domain.repositories.PreferencesRepository
import com.gondarsmartq.patient.domain.repositories.SystemHealthRepository
import kotlinx.coroutines.flow.Flow
import javax.inject.Inject

class CheckBackendHealthUseCase @Inject constructor(
    private val systemHealthRepository: SystemHealthRepository,
) {
    suspend operator fun invoke(): AppResult<HealthStatusSnapshot> =
        systemHealthRepository.checkBackendHealth()
}

class ObserveOnboardingCompletedUseCase @Inject constructor(
    private val preferencesRepository: PreferencesRepository,
) {
    operator fun invoke(): Flow<Boolean> = preferencesRepository.observeOnboardingCompleted()
}

class CompleteOnboardingUseCase @Inject constructor(
    private val preferencesRepository: PreferencesRepository,
) {
    suspend operator fun invoke() = preferencesRepository.markOnboardingCompleted()
}

class RegisterPatientUseCase @Inject constructor(
    private val authRepository: AuthRepository,
) {
    suspend operator fun invoke(
        fullName: String,
        phoneNumber: String,
        email: String?,
        password: String,
        passwordConfirm: String,
    ): AppResult<UserResponse> = authRepository.register(
        fullName = fullName,
        phoneNumber = phoneNumber,
        email = email,
        password = password,
        passwordConfirm = passwordConfirm,
    )
}

class LoginPatientUseCase @Inject constructor(
    private val authRepository: AuthRepository,
) {
    suspend operator fun invoke(
        identifier: String,
        password: String,
    ): AppResult<UserResponse> = authRepository.login(identifier, password)
}

class RestoreSessionUseCase @Inject constructor(
    private val authRepository: AuthRepository,
) {
    suspend operator fun invoke(): AuthSessionState = authRepository.restoreSession()
}

class LogoutPatientUseCase @Inject constructor(
    private val authRepository: AuthRepository,
) {
    suspend operator fun invoke(): LogoutResult = authRepository.logout()
}
