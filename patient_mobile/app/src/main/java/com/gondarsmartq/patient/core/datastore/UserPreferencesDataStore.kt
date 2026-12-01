package com.gondarsmartq.patient.core.datastore

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import java.io.IOException
import javax.inject.Inject
import javax.inject.Singleton

private val Context.userPrefsDataStore: DataStore<Preferences> by preferencesDataStore(
    name = "gondarsmartq_user_preferences",
)

/**
 * Non-sensitive UI & connection preferences stored in Jetpack DataStore.
 * Never store passwords, JWTs, or sensitive PII here.
 */
@Singleton
class UserPreferencesDataStore @Inject constructor(
    @ApplicationContext private val context: Context,
) {
    private object Keys {
        val ONBOARDING_COMPLETED = booleanPreferencesKey("onboarding_completed")
        val DEBUG_SERVER_BASE_URL = stringPreferencesKey("debug_server_base_url")
    }

    val onboardingCompletedFlow: Flow<Boolean> = context.userPrefsDataStore.data
        .catch { exception ->
            if (exception is IOException) emit(emptyPreferences()) else throw exception
        }
        .map { prefs -> prefs[Keys.ONBOARDING_COMPLETED] ?: false }

    val debugServerBaseUrlFlow: Flow<String?> = context.userPrefsDataStore.data
        .catch { exception ->
            if (exception is IOException) emit(emptyPreferences()) else throw exception
        }
        .map { prefs -> prefs[Keys.DEBUG_SERVER_BASE_URL] }

    suspend fun setOnboardingCompleted(completed: Boolean) {
        context.userPrefsDataStore.edit { prefs ->
            prefs[Keys.ONBOARDING_COMPLETED] = completed
        }
    }

    suspend fun setDebugServerBaseUrl(url: String?) {
        context.userPrefsDataStore.edit { prefs ->
            val sanitized = url?.trim().orEmpty()
            if (sanitized.isEmpty()) {
                prefs.remove(Keys.DEBUG_SERVER_BASE_URL)
            } else {
                prefs[Keys.DEBUG_SERVER_BASE_URL] = sanitized
            }
        }
    }
}
