package com.gondarsmartq.patient.core.network

import com.gondarsmartq.patient.BuildConfig
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.Interceptor
import okhttp3.Response
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Holds an optional debug/physical-device backend base URL override (disabled in release builds).
 */
@Singleton
class ApiBaseUrlHolder @Inject constructor() {
    @Volatile
    private var overrideUrl: String? = null

    fun setDebugOverride(rawUrl: String?) {
        if (!BuildConfig.ALLOW_USER_SERVER_OVERRIDE) return
        overrideUrl = rawUrl?.takeIf { it.isNotBlank() }?.let { NetworkConfig.normalizeBaseUrl(it) }
    }

    fun activeBaseUrl(): String =
        if (BuildConfig.ALLOW_USER_SERVER_OVERRIDE && !overrideUrl.isNullOrBlank()) {
            overrideUrl!!
        } else {
            BuildConfig.API_BASE_URL
        }
}

/**
 * Rewrites host/port/scheme in debug builds when testing against a physical-device LAN or tunnel URL.
 */
class DynamicBaseUrlInterceptor @Inject constructor(
    private val baseUrlHolder: ApiBaseUrlHolder,
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()
        if (!BuildConfig.ALLOW_USER_SERVER_OVERRIDE) {
            return chain.proceed(original)
        }
        val activeUrl = baseUrlHolder.activeBaseUrl().toHttpUrlOrNull() ?: return chain.proceed(original)
        if (original.url.host == activeUrl.host &&
            original.url.port == activeUrl.port &&
            original.url.scheme == activeUrl.scheme
        ) {
            return chain.proceed(original)
        }

        val updatedUrl = original.url.newBuilder()
            .scheme(activeUrl.scheme)
            .host(activeUrl.host)
            .port(activeUrl.port)
            .build()

        return chain.proceed(original.newBuilder().url(updatedUrl).build())
    }
}
