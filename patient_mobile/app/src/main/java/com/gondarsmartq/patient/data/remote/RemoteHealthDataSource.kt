package com.gondarsmartq.patient.data.remote

import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.network.HealthApiService
import com.gondarsmartq.patient.core.network.safeApiCall
import com.gondarsmartq.patient.data.models.HealthResponse
import javax.inject.Inject

class RemoteHealthDataSource @Inject constructor(
    private val healthApiService: HealthApiService,
) {
    suspend fun fetchHealth(): AppResult<HealthResponse> = safeApiCall {
        healthApiService.getHealth()
    }
}
