package com.gondarsmartq.patient.core.network

import okhttp3.Authenticator
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Intercepts HTTP 401 responses on protected endpoints and performs synchronized single-flight
 * refresh rotation via RefreshSessionCoordinator (never retrying more than once per request chain).
 */
@Singleton
class TokenAuthenticator @Inject constructor(
    private val refreshCoordinator: RefreshSessionCoordinator,
) : Authenticator {

    override fun authenticate(route: Route?, response: Response): Request? {
        if (AuthInterceptor.isPublicEndpoint(response.request.url.encodedPath)) {
            return null
        }

        if (responseCount(response) >= MAX_AUTH_RETRY_COUNT) {
            return null
        }

        val failedAccessToken = response.request
            .header("Authorization")
            ?.removePrefix("Bearer ")
            ?.trim()
            ?.takeIf { it.isNotEmpty() }
            ?: return null

        return when (val outcome = refreshCoordinator.refreshSynchronously(failedAccessToken)) {
            is RefreshOutcome.Rotated -> {
                response.request.newBuilder()
                    .header("Authorization", "Bearer ${outcome.tokenPair.accessToken}")
                    .build()
            }
            is RefreshOutcome.AlreadyRotated -> {
                response.request.newBuilder()
                    .header("Authorization", "Bearer ${outcome.accessToken}")
                    .build()
            }
            is RefreshOutcome.InvalidSession,
            is RefreshOutcome.RejectedNonPatient,
            is RefreshOutcome.TransientFailure -> null
        }
    }

    private fun responseCount(response: Response): Int {
        var count = 1
        var prior = response.priorResponse
        while (prior != null) {
            count++
            prior = prior.priorResponse
        }
        return count
    }

    private companion object {
        const val MAX_AUTH_RETRY_COUNT = 2
    }
}
