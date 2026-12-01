package com.gondarsmartq.patient

import android.content.SharedPreferences
import com.gondarsmartq.patient.core.datastore.KeystoreEncryptedTokenStorage
import com.gondarsmartq.patient.core.datastore.TokenCipher
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.security.SecureRandom
import java.util.Base64
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

private class InMemorySharedPreferences : SharedPreferences {
    val map = LinkedHashMap<String, Any?>()

    override fun getAll(): MutableMap<String, *> = HashMap(map)
    override fun getString(key: String?, defValue: String?): String? = map[key] as? String ?: defValue
    override fun getStringSet(key: String?, defValues: MutableSet<String>?): MutableSet<String>? = defValues
    override fun getInt(key: String?, defValue: Int): Int = map[key] as? Int ?: defValue
    override fun getLong(key: String?, defValue: Long): Long = map[key] as? Long ?: defValue
    override fun getFloat(key: String?, defValue: Float): Float = map[key] as? Float ?: defValue
    override fun getBoolean(key: String?, defValue: Boolean): Boolean = map[key] as? Boolean ?: defValue
    override fun contains(key: String?): Boolean = map.containsKey(key)
    override fun registerOnSharedPreferenceChangeListener(listener: SharedPreferences.OnSharedPreferenceChangeListener?) {}
    override fun unregisterOnSharedPreferenceChangeListener(listener: SharedPreferences.OnSharedPreferenceChangeListener?) {}

    override fun edit(): SharedPreferences.Editor = object : SharedPreferences.Editor {
        private val pending = LinkedHashMap<String, Any?>()
        private var clearAll = false

        override fun putString(key: String?, value: String?): SharedPreferences.Editor = apply {
            if (key != null) pending[key] = value
        }
        override fun putStringSet(key: String?, values: MutableSet<String>?): SharedPreferences.Editor = this
        override fun putInt(key: String?, value: Int): SharedPreferences.Editor = this
        override fun putLong(key: String?, value: Long): SharedPreferences.Editor = this
        override fun putFloat(key: String?, value: Float): SharedPreferences.Editor = this
        override fun putBoolean(key: String?, value: Boolean): SharedPreferences.Editor = this
        override fun remove(key: String?): SharedPreferences.Editor = apply {
            if (key != null) pending[key] = null
        }
        override fun clear(): SharedPreferences.Editor = apply { clearAll = true }
        override fun commit(): Boolean {
            if (clearAll) map.clear()
            pending.forEach { (k, v) -> if (v == null) map.remove(k) else map[k] = v }
            return true
        }
        override fun apply() {
            commit()
        }
    }
}

private class JvmAesGcmTokenCipher : TokenCipher {
    var secretKey: SecretKey = generateKey()
    var failNextEncrypt = false
    var resetCount = 0

    private fun generateKey(): SecretKey {
        val gen = KeyGenerator.getInstance("AES")
        gen.init(256, SecureRandom())
        return gen.generateKey()
    }

    override fun encrypt(plainText: String): String {
        if (failNextEncrypt) {
            failNextEncrypt = false
            throw IllegalStateException("Key invalidated")
        }
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, secretKey)
        val iv = cipher.iv
        val cipherBytes = cipher.doFinal(plainText.toByteArray(Charsets.UTF_8))
        val combined = ByteArray(1 + iv.size + cipherBytes.size)
        combined[0] = iv.size.toByte()
        System.arraycopy(iv, 0, combined, 1, iv.size)
        System.arraycopy(cipherBytes, 0, combined, 1 + iv.size, cipherBytes.size)
        return Base64.getEncoder().encodeToString(combined)
    }

    override fun decrypt(encodedCipherText: String): String {
        val combined = Base64.getDecoder().decode(encodedCipherText)
        val ivLen = combined[0].toInt() and 0xFF
        val iv = combined.copyOfRange(1, 1 + ivLen)
        val cipherBytes = combined.copyOfRange(1 + ivLen, combined.size)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, secretKey, GCMParameterSpec(128, iv))
        return String(cipher.doFinal(cipherBytes), Charsets.UTF_8)
    }

    override fun resetKey() {
        resetCount++
        secretKey = generateKey()
    }
}

class KeystoreEncryptedTokenStorageTest {

    @Test
    fun `saveTokens encrypts values on disk and retrieves decrypted tokens cleanly`() = runTest {
        val prefs = InMemorySharedPreferences()
        val cipher = JvmAesGcmTokenCipher()
        val storage = KeystoreEncryptedTokenStorage(prefs, cipher)

        storage.saveTokens("access.jwt.one", "refresh.jwt.one")

        // Underlying preference values must NOT be plaintext tokens
        val rawAccess = prefs.getString("access_token_enc", null)
        val rawRefresh = prefs.getString("refresh_token_enc", null)
        assertNotEquals("access.jwt.one", rawAccess)
        assertNotEquals("refresh.jwt.one", rawRefresh)

        assertEquals("access.jwt.one", storage.getAccessToken())
        assertEquals("refresh.jwt.one", storage.getRefreshToken())

        // Re-initializing from encrypted prefs decrypts cleanly
        val rehydrated = KeystoreEncryptedTokenStorage(prefs, cipher)
        assertEquals("access.jwt.one", rehydrated.getAccessToken())
        assertEquals("refresh.jwt.one", rehydrated.getRefreshToken())
    }

    @Test
    fun `corrupted ciphertext or invalidated key wipes stale tokens cleanly on startup`() = runTest {
        val prefs = InMemorySharedPreferences()
        val cipher = JvmAesGcmTokenCipher()
        val storage = KeystoreEncryptedTokenStorage(prefs, cipher)
        storage.saveTokens("access.jwt", "refresh.jwt")

        // Corrupt stored ciphertext and simulate key change
        prefs.map["access_token_enc"] = "not-valid-cipher"
        cipher.secretKey = JvmAesGcmTokenCipher().secretKey

        val rehydrated = KeystoreEncryptedTokenStorage(prefs, cipher)
        assertNull(rehydrated.getAccessToken())
        assertNull(rehydrated.getRefreshToken())
        assertFalse(prefs.contains("access_token_enc"))
        assertFalse(prefs.contains("refresh_token_enc"))
        assertTrue(cipher.resetCount >= 1)
    }

    @Test
    fun `encrypt recovers cleanly after invalidated key by resetting key once`() = runTest {
        val prefs = InMemorySharedPreferences()
        val cipher = JvmAesGcmTokenCipher().apply { failNextEncrypt = true }
        val storage = KeystoreEncryptedTokenStorage(prefs, cipher)

        storage.saveTokens("access.recovered", "refresh.recovered")
        assertEquals(1, cipher.resetCount)
        assertEquals("access.recovered", storage.getAccessToken())
        assertEquals("refresh.recovered", storage.getRefreshToken())
    }
}
