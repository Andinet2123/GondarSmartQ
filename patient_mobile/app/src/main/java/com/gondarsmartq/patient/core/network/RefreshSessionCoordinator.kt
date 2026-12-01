package com.gondarsmartq.patient.core.network

import com.gondarsmartq.patient.core.datastore.TokenStorage
import com.gondarsmartq.patient.data.models.RefreshRequest
import com.gondarsmartq.patient.data.models.TokenPairResponse
import com.gondarsmartq.patient.data.models.UserRole
import com.gondarsmartq.patient.domain.models.AuthSessionState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.IOException
import javax.inject.Inject
import javax.inject.Singleton

sealed interface RefreshOutcome {
    data class Rotated(val tokenPair: TokenPairResponse) : RefreshOutcome
    data class AlreadyRotated(val accessToken: String) : RefreshOutcome
    data class InvalidSession(val reason: String) : RefreshOutcome
    data class RejectedNonPatient(val reason: String) : RefreshOutcome
    data class TransientFailure(val reason: String) : RefreshOutcome
}

/**
 * Synchronizes refresh-token rotation across concurrent 401 failures and startup session checks.
 *
 * Because Core Backend invalidates the entire user token family if an already-rotated refresh token
 * is replayed, all refresh calls execute inside a strict single-flight lock and verify whether a
 * concurrent call already rotated the access token before sending /api/v1/auth/refresh.
 */
@Singleton
class RefreshSessionCoordinator @Inject constructor(
    private val tokenStorage: TokenStorage,
    private val refreshApiService: TokenRefreshApiService,
    private val sessionStateManager: SessionStateManager,
) {
    private val refreshLock = Any()

    suspend fun refreshIfNeeded(failedAccessToken: String? = null): RefreshOutcome =
        withContext(Dispatchers.IO) {
            refreshSynchronously(failedAccessToken)
        }

    fun refreshSynchronously(failedAccessToken: String?): RefreshOutcome = synchronized(refreshLock) {
        val currentAccess = tokenStorage.currentAccessTokenSync()
        if (!failedAccessToken.isNullOrBlank() &&
            !currentAccess.isNullOrBlank() &&
            currentAccess != failedAccessToken
        ) {
            return@synchronized RefreshOutcome.AlreadyRotated(currentAccess)
        }

        val currentRefresh = tokenStorage.currentRefreshTokenSync()
        if (currentRefresh.isNullOrBlank()) {
            tokenStorage.clearTokensSync()
            sessionStateManager.updateState(
                AuthSessionState.Unauthenticated("Your session has expired. Please sign in again."),
            )
            return@synchronized RefreshOutcome.InvalidSession("No refresh token available.")
        }

        return@synchronized try {
            val response = refreshApiService.refreshCall(RefreshRequest(currentRefresh)).execute()
            if (response.isSuccessful) {
                val pair = response.body()
                    ?: return@synchronized RefreshOutcome.TransientFailure("Empty refresh response.")

                if (pair.user.role != UserRole.PATIENT) {
                    tokenStorage.clearTokensSync()
                    val msg = "This app is restricted to PATIENT accounts."
                    sessionStateManager.updateState(AuthSessionState.Unauthenticated(msg))
                    return@synchronized RefreshOutcome.RejectedNonPatient(msg)
                }

                tokenStorage.saveTokensSync(pair.accessToken, pair.refreshToken)
                sessionStateManager.updateState(AuthSessionState.Authenticated(pair.user))
                RefreshOutcome.Rotated(pair)
            } else {
                val code = response.code()
                val rawBody = runCatching { response.errorBody()?.string() }.getOrNull()
                val parsed = ApiErrorParser.parseHttpError(code, rawBody)

                if (code == 401 || code == 403 || code == 422) {
                    tokenStorage.clearTokensSync()
                    sessionStateManager.updateState(
                        AuthSessionState.Unauthenticated(parsed.userMessage),
                    )
                    RefreshOutcome.InvalidSession(parsed.userMessage)
                } else {
                    RefreshOutcome.TransientFailure(parsed.userMessage)
                }
            }
        } catch (_: IOException) {
            // Preserve tokens on transient network/server outage so user is not falsely logged out
            RefreshOutcome.TransientFailure(
                "Unable to reach the GondarSmartQ server to verify your session.",
            )
        } catch (_: Exception) {
            RefreshOutcome.TransientFailure("Unexpected error while refreshing session.")
        }
    }
}
