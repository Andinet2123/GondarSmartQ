package com.gondarsmartq.patient.core.datastore

import android.content.Context
import android.content.SharedPreferences
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.withContext
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Thread-safe encrypted token store backed by MODE_PRIVATE SharedPreferences + Android Keystore AES-256-GCM.
 *
 * Security invariants:
 * - Tokens are written atomically via synchronous commit() under lock so concurrent rotation never leaves mixed pairs.
 * - Corrupted ciphertext or invalidated Keystore keys wipe local encrypted entries safely instead of crashing.
 * - Tokens are never logged and excluded from cloud/device backups.
 */
@Singleton
class KeystoreEncryptedTokenStorage internal constructor(
    private val prefs: SharedPreferences,
    private val tokenCipher: TokenCipher,
) : TokenStorage {

    @Inject
    constructor(
        @ApplicationContext context: Context,
        tokenCipher: TokenCipher,
    ) : this(
        prefs = context.getSharedPreferences(PREFS_FILE_NAME, Context.MODE_PRIVATE),
        tokenCipher = tokenCipher,
    )

    private val lock = Any()

    @Volatile
    private var cachedAccessToken: String? = null

    @Volatile
    private var cachedRefreshToken: String? = null

    private val sessionStateFlow: MutableStateFlow<Boolean>

    init {
        hydrateInitialTokensLocked()
        sessionStateFlow = MutableStateFlow(cachedAccessToken != null || cachedRefreshToken != null)
    }

    private fun hydrateInitialTokensLocked() {
        synchronized(lock) {
            cachedAccessToken = readAndRecoverDecrypted(KEY_ACCESS_TOKEN)
            cachedRefreshToken = readAndRecoverDecrypted(KEY_REFRESH_TOKEN)
        }
    }

    override suspend fun saveTokens(accessToken: String, refreshToken: String) {
        withContext(Dispatchers.IO) {
            saveTokensSync(accessToken, refreshToken)
        }
    }

    override fun saveTokensSync(accessToken: String, refreshToken: String) {
        synchronized(lock) {
            val (encAccess, encRefresh) = try {
                tokenCipher.encrypt(accessToken) to tokenCipher.encrypt(refreshToken)
            } catch (_: Exception) {
                // Recover once if the hardware Keystore key was invalidated (e.g. lock-screen reset)
                clearEncryptedPrefsLocked()
                tokenCipher.resetKey()
                tokenCipher.encrypt(accessToken) to tokenCipher.encrypt(refreshToken)
            }

            val committed = prefs.edit()
                .putString(KEY_ACCESS_TOKEN, encAccess)
                .putString(KEY_REFRESH_TOKEN, encRefresh)
                .commit()

            if (!committed) {
                throw IllegalStateException("Unable to persist encrypted session tokens.")
            }
            cachedAccessToken = accessToken
            cachedRefreshToken = refreshToken
            sessionStateFlow.value = true
        }
    }

    override suspend fun getAccessToken(): String? = withContext(Dispatchers.IO) {
        currentAccessTokenSync()
    }

    override suspend fun getRefreshToken(): String? = withContext(Dispatchers.IO) {
        currentRefreshTokenSync()
    }

    override fun currentAccessTokenSync(): String? = synchronized(lock) {
        cachedAccessToken ?: readAndRecoverDecrypted(KEY_ACCESS_TOKEN)?.also {
            cachedAccessToken = it
        }
    }

    override fun currentRefreshTokenSync(): String? = synchronized(lock) {
        cachedRefreshToken ?: readAndRecoverDecrypted(KEY_REFRESH_TOKEN)?.also {
            cachedRefreshToken = it
        }
    }

    override fun hasStoredSessionFlow(): Flow<Boolean> = sessionStateFlow.asStateFlow()

    override suspend fun clearTokens() {
        withContext(Dispatchers.IO) {
            clearTokensSync()
        }
    }

    override fun clearTokensSync() {
        synchronized(lock) {
            clearEncryptedPrefsLocked()
            cachedAccessToken = null
            cachedRefreshToken = null
            sessionStateFlow.value = false
        }
    }

    private fun readAndRecoverDecrypted(key: String): String? {
        val encoded = prefs.getString(key, null) ?: return null
        return try {
            tokenCipher.decrypt(encoded).takeIf { it.isNotBlank() }
        } catch (_: Exception) {
            // Wipe stale/corrupted tokens cleanly when decryption fails (missing key, tampered cipher, etc.)
            clearEncryptedPrefsLocked()
            cachedAccessToken = null
            cachedRefreshToken = null
            tokenCipher.resetKey()
            null
        }
    }

    private fun clearEncryptedPrefsLocked() {
        prefs.edit()
            .remove(KEY_ACCESS_TOKEN)
            .remove(KEY_REFRESH_TOKEN)
            .commit()
    }

    private companion object {
        const val PREFS_FILE_NAME = "gondarsmartq_secure_tokens"
        const val KEY_ACCESS_TOKEN = "access_token_enc"
        const val KEY_REFRESH_TOKEN = "refresh_token_enc"
    }
}
