package com.gondarsmartq.patient.data.local

import com.gondarsmartq.patient.core.datastore.UserPreferencesDataStore
import kotlinx.coroutines.flow.Flow
import javax.inject.Inject

class PreferencesLocalDataSource @Inject constructor(
    private val preferencesDataStore: UserPreferencesDataStore,
) {
    val onboardingCompleted: Flow<Boolean> = preferencesDataStore.onboardingCompletedFlow
    val debugServerBaseUrl: Flow<String?> = preferencesDataStore.debugServerBaseUrlFlow

    suspend fun setOnboardingCompleted(completed: Boolean) =
        preferencesDataStore.setOnboardingCompleted(completed)

    suspend fun setDebugServerBaseUrl(url: String?) =
        preferencesDataStore.setDebugServerBaseUrl(url)
}
