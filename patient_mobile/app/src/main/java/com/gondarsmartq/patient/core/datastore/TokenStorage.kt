package com.gondarsmartq.patient.core.datastore

import kotlinx.coroutines.flow.Flow

/**
 * Contract for hardware-backed JWT token storage.
 * Never persists passwords and never logs token values.
 */
interface TokenStorage {
    suspend fun saveTokens(accessToken: String, refreshToken: String)
    fun saveTokensSync(accessToken: String, refreshToken: String)
    suspend fun getAccessToken(): String?
    suspend fun getRefreshToken(): String?
    fun currentAccessTokenSync(): String?
    fun currentRefreshTokenSync(): String?
    fun hasStoredSessionFlow(): Flow<Boolean>
    suspend fun clearTokens()
    fun clearTokensSync()
}
