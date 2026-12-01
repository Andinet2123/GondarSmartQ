package com.gondarsmartq.patient.data.repositories

import com.gondarsmartq.patient.core.common.AppError
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.common.InputValidators
import com.gondarsmartq.patient.core.database.FacilityCacheDao
import com.gondarsmartq.patient.core.database.QueueSnapshotDao
import com.gondarsmartq.patient.core.datastore.TokenStorage
import com.gondarsmartq.patient.core.network.RefreshOutcome
import com.gondarsmartq.patient.core.network.RefreshSessionCoordinator
import com.gondarsmartq.patient.core.network.SessionStateManager
import com.gondarsmartq.patient.data.models.LoginRequest
import com.gondarsmartq.patient.data.models.RegisterRequest
import com.gondarsmartq.patient.data.models.UserResponse
import com.gondarsmartq.patient.data.models.UserRole
import com.gondarsmartq.patient.data.remote.RemoteAuthDataSource
import com.gondarsmartq.patient.domain.models.AuthSessionState
import com.gondarsmartq.patient.domain.models.LogoutResult
import com.gondarsmartq.patient.domain.repositories.AuthRepository
import kotlinx.coroutines.flow.StateFlow
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class AuthRepositoryImpl @Inject constructor(
    private val remoteAuthDataSource: RemoteAuthDataSource,
    private val tokenStorage: TokenStorage,
    private val refreshCoordinator: RefreshSessionCoordinator,
    private val sessionStateManager: SessionStateManager,
    private val facilityCacheDao: FacilityCacheDao,
    private val queueSnapshotDao: QueueSnapshotDao,
) : AuthRepository {

    override val sessionState: StateFlow<AuthSessionState> = sessionStateManager.sessionState
    override val pendingLoginIdentifier: StateFlow<String?> = sessionStateManager.pendingLoginIdentifier

    override suspend fun register(
        fullName: String,
        phoneNumber: String,
        email: String?,
        password: String,
        passwordConfirm: String,
    ): AppResult<UserResponse> {
        val request = RegisterRequest(
            fullName = InputValidators.normalizeFullName(fullName),
            phoneNumber = InputValidators.normalizeEthiopianPhone(phoneNumber),
            email = email?.let { InputValidators.normalizeOptionalEmail(it) },
            password = password,
            passwordConfirm = passwordConfirm,
        )

        return when (val result = remoteAuthDataSource.register(request)) {
            is AppResult.Success -> {
                if (result.data.role != UserRole.PATIENT) {
                    AppResult.Error(
                        AppError.HttpError(
                            statusCode = 403,
                            userMessage = "Public registration only permits PATIENT accounts.",
                        ),
                    )
                } else {
                    sessionStateManager.setPendingLoginIdentifier(result.data.phoneNumber)
                    sessionStateManager.updateState(
                        AuthSessionState.Unauthenticated(
                            noticeMessage = "Account created for ${result.data.phoneNumber}. Please sign in.",
                        ),
                    )
                    result
                }
            }
            is AppResult.Error -> result
        }
    }

    override suspend fun login(
        identifier: String,
        password: String,
    ): AppResult<UserResponse> {
        val normalizedId = InputValidators.normalizeLoginIdentifier(identifier)
        val request = LoginRequest(identifier = normalizedId, password = password)

        return when (val result = remoteAuthDataSource.login(request)) {
            is AppResult.Success -> {
                val pair = result.data
                if (pair.user.role != UserRole.PATIENT) {
                    // Best-effort revoke privileged session immediately so tokens never persist on patient app
                    runCatching { remoteAuthDataSource.logout(pair.refreshToken) }
                    tokenStorage.clearTokens()
                    val roleMsg = "This mobile app is restricted to PATIENT accounts. ${pair.user.role.name} accounts must use the Staff Dashboard."
                    sessionStateManager.updateState(AuthSessionState.Unauthenticated(roleMsg))
                    AppResult.Error(AppError.HttpError(statusCode = 403, userMessage = roleMsg))
                } else if (!pair.user.isActive) {
                    tokenStorage.clearTokens()
                    val msg = "Account is inactive."
                    sessionStateManager.updateState(AuthSessionState.Unauthenticated(msg))
                    AppResult.Error(AppError.HttpError(statusCode = 403, userMessage = msg))
                } else {
                    tokenStorage.saveTokens(pair.accessToken, pair.refreshToken)
                    sessionStateManager.setPendingLoginIdentifier(null)
                    sessionStateManager.updateState(AuthSessionState.Authenticated(pair.user))
                    AppResult.Success(pair.user)
                }
            }
            is AppResult.Error -> result
        }
    }

    override suspend fun restoreSession(): AuthSessionState {
        sessionStateManager.updateState(AuthSessionState.Initializing)

        val accessToken = tokenStorage.getAccessToken()
        val refreshToken = tokenStorage.getRefreshToken()

        if (accessToken.isNullOrBlank() && refreshToken.isNullOrBlank()) {
            val unauth = AuthSessionState.Unauthenticated()
            sessionStateManager.updateState(unauth)
            return unauth
        }

        // If access token is missing but refresh token remains encrypted, attempt rotation first
        if (accessToken.isNullOrBlank() && !refreshToken.isNullOrBlank()) {
            when (val refreshOutcome = refreshCoordinator.refreshIfNeeded(failedAccessToken = null)) {
                is RefreshOutcome.Rotated -> {
                    val authed = AuthSessionState.Authenticated(refreshOutcome.tokenPair.user)
                    sessionStateManager.updateState(authed)
                    return authed
                }
                is RefreshOutcome.InvalidSession -> {
                    val unauth = AuthSessionState.Unauthenticated(refreshOutcome.reason)
                    sessionStateManager.updateState(unauth)
                    return unauth
                }
                is RefreshOutcome.RejectedNonPatient -> {
                    val unauth = AuthSessionState.Unauthenticated(refreshOutcome.reason)
                    sessionStateManager.updateState(unauth)
                    return unauth
                }
                is RefreshOutcome.TransientFailure -> {
                    val unavailable = AuthSessionState.ServerUnavailable(refreshOutcome.reason)
                    sessionStateManager.updateState(unavailable)
                    return unavailable
                }
                is RefreshOutcome.AlreadyRotated -> Unit
            }
        }

        return when (val meResult = remoteAuthDataSource.getMe()) {
            is AppResult.Success -> {
                val user = meResult.data
                if (user.role != UserRole.PATIENT) {
                    val currentRefresh = tokenStorage.getRefreshToken()
                    if (!currentRefresh.isNullOrBlank()) {
                        runCatching { remoteAuthDataSource.logout(currentRefresh) }
                    }
                    tokenStorage.clearTokens()
                    val unauth = AuthSessionState.Unauthenticated(
                        "This mobile app is restricted to PATIENT accounts (${user.role.name} rejected).",
                    )
                    sessionStateManager.updateState(unauth)
                    unauth
                } else if (!user.isActive) {
                    tokenStorage.clearTokens()
                    val unauth = AuthSessionState.Unauthenticated("Account is inactive.")
                    sessionStateManager.updateState(unauth)
                    unauth
                } else {
                    val authed = AuthSessionState.Authenticated(user)
                    sessionStateManager.updateState(authed)
                    authed
                }
            }
            is AppResult.Error -> {
                val err = meResult.error
                when {
                    err is AppError.HttpError && (err.statusCode == 401 || err.statusCode == 403) -> {
                        tokenStorage.clearTokens()
                        val unauth = AuthSessionState.Unauthenticated(err.userMessage)
                        sessionStateManager.updateState(unauth)
                        unauth
                    }
                    else -> {
                        // Network or 5xx backend unavailability: do NOT erase tokens or falsely log user out
                        val unavailable = AuthSessionState.ServerUnavailable(err.userMessage)
                        sessionStateManager.updateState(unavailable)
                        unavailable
                    }
                }
            }
        }
    }

    override suspend fun logout(): LogoutResult {
        val currentRefresh = tokenStorage.getRefreshToken()
        var revokedRemotely = false

        if (!currentRefresh.isNullOrBlank()) {
            val remoteResult = runCatching { remoteAuthDataSource.logout(currentRefresh) }.getOrNull()
            revokedRemotely = remoteResult is AppResult.Success
        } else {
            revokedRemotely = true
        }

        tokenStorage.clearTokens()
        runCatching { facilityCacheDao.clearAll() }
        runCatching { queueSnapshotDao.clearAll() }

        val notice = if (revokedRemotely) {
            "Signed out securely."
        } else {
            "Local session cleared (server unreachable to revoke refresh token)."
        }
        sessionStateManager.updateState(AuthSessionState.Unauthenticated(notice))
        return LogoutResult(serverSessionRevoked = revokedRemotely, noticeMessage = notice)
    }

    override fun consumeSessionNotice() {
        sessionStateManager.consumeNotice()
    }

    override fun clearPendingLoginIdentifier() {
        sessionStateManager.setPendingLoginIdentifier(null)
    }
}
