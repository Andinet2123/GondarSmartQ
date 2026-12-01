package com.gondarsmartq.patient.core.network

import com.gondarsmartq.patient.core.datastore.TokenStorage
import okhttp3.Interceptor
import okhttp3.Response
import javax.inject.Inject

/**
 * Attaches Bearer JWT authorization headers on protected Core Backend routes.
 * Skips public authentication and health routes and never logs token values.
 */
class AuthInterceptor @Inject constructor(
    private val tokenStorage: TokenStorage,
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()
        val encodedPath = original.url.encodedPath

        if (isPublicEndpoint(encodedPath)) {
            return chain.proceed(original)
        }

        val accessToken = tokenStorage.currentAccessTokenSync()
        if (accessToken.isNullOrBlank()) {
            return chain.proceed(original)
        }

        val authorized = original.newBuilder()
            .header("Authorization", "Bearer $accessToken")
            .build()
        return chain.proceed(authorized)
    }

    companion object {
        private val PUBLIC_PATHS = setOf(
            "/health",
            "/api/v1/health",
            "/api/v1/auth/login",
            "/api/v1/auth/register",
            "/api/v1/auth/refresh",
            "/api/v1/auth/logout",
        )

        fun isPublicEndpoint(encodedPath: String): Boolean = PUBLIC_PATHS.contains(encodedPath)
    }
}
