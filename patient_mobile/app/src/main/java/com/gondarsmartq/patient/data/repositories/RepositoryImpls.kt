package com.gondarsmartq.patient.data.repositories

import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.network.ApiBaseUrlHolder
import com.gondarsmartq.patient.data.local.PreferencesLocalDataSource
import com.gondarsmartq.patient.data.remote.RemoteHealthDataSource
import com.gondarsmartq.patient.domain.models.HealthStatusSnapshot
import com.gondarsmartq.patient.domain.repositories.PreferencesRepository
import com.gondarsmartq.patient.domain.repositories.SystemHealthRepository
import kotlinx.coroutines.flow.Flow
import javax.inject.Inject

class SystemHealthRepositoryImpl @Inject constructor(
    private val remoteHealthDataSource: RemoteHealthDataSource,
) : SystemHealthRepository {
    override suspend fun checkBackendHealth(): AppResult<HealthStatusSnapshot> {
        return when (val result = remoteHealthDataSource.fetchHealth()) {
            is AppResult.Success -> AppResult.Success(
                HealthStatusSnapshot(
                    isConnected = result.data.status.equals("ok", ignoreCase = true),
                    databaseStatus = result.data.database,
                    environment = result.data.environment,
                    version = result.data.version,
                ),
            )
            is AppResult.Error -> result
        }
    }
}

class PreferencesRepositoryImpl @Inject constructor(
    private val localDataSource: PreferencesLocalDataSource,
    private val baseUrlHolder: ApiBaseUrlHolder,
) : PreferencesRepository {
    override fun observeOnboardingCompleted(): Flow<Boolean> = localDataSource.onboardingCompleted

    override fun observeDebugServerBaseUrl(): Flow<String?> = localDataSource.debugServerBaseUrl

    override suspend fun markOnboardingCompleted() {
        localDataSource.setOnboardingCompleted(true)
    }

    override suspend fun saveDebugServerBaseUrl(url: String?) {
        baseUrlHolder.setDebugOverride(url)
        localDataSource.setDebugServerBaseUrl(url)
    }
}
