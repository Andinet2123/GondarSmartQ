package com.gondarsmartq.patient

import android.app.Application
import androidx.hilt.work.HiltWorkerFactory
import androidx.work.Configuration
import com.gondarsmartq.patient.core.network.ApiBaseUrlHolder
import com.gondarsmartq.patient.domain.repositories.PreferencesRepository
import dagger.hilt.android.HiltAndroidApp
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltAndroidApp
class GondarSmartQApplication : Application(), Configuration.Provider {

    @Inject
    lateinit var workerFactory: HiltWorkerFactory

    @Inject
    lateinit var preferencesRepository: PreferencesRepository

    @Inject
    lateinit var apiBaseUrlHolder: ApiBaseUrlHolder

    private val appScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onCreate() {
        super.onCreate()
        if (BuildConfig.ALLOW_USER_SERVER_OVERRIDE) {
            appScope.launch {
                val savedOverride = preferencesRepository.observeDebugServerBaseUrl().first()
                runCatching { apiBaseUrlHolder.setDebugOverride(savedOverride) }
            }
        }
    }

    override val workManagerConfiguration: Configuration
        get() = Configuration.Builder()
            .setWorkerFactory(workerFactory)
            .build()
}
