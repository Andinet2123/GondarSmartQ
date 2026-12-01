package com.gondarsmartq.patient.core.network

import java.net.URI

/**
 * Normalizes and validates Core Backend base URLs for emulator, physical-device LAN, and release HTTPS use.
 */
object NetworkConfig {

    fun normalizeBaseUrl(rawUrl: String): String {
        val trimmed = rawUrl.trim()
        require(trimmed.isNotEmpty()) { "API base URL must not be empty." }
        val uri = URI(trimmed)
        val scheme = uri.scheme?.lowercase()
        require(scheme == "http" || scheme == "https") {
            "API base URL must start with http:// or https://"
        }
        require(!uri.host.isNullOrBlank()) {
            "API base URL must contain a valid hostname or IP address."
        }
        return if (trimmed.endsWith("/")) trimmed else "$trimmed/"
    }

    fun isValidBaseUrl(rawUrl: String): Boolean = runCatching {
        normalizeBaseUrl(rawUrl)
    }.isSuccess

    fun isHttpsUrl(rawUrl: String): Boolean = runCatching {
        URI(normalizeBaseUrl(rawUrl)).scheme.equals("https", ignoreCase = true)
    }.getOrDefault(false)
}
