package com.gondarsmartq.patient.data.remote

import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.network.AuthApiService
import com.gondarsmartq.patient.core.network.safeApiCall
import com.gondarsmartq.patient.data.models.LoginRequest
import com.gondarsmartq.patient.data.models.LogoutRequest
import com.gondarsmartq.patient.data.models.MessageResponse
import com.gondarsmartq.patient.data.models.RegisterRequest
import com.gondarsmartq.patient.data.models.TokenPairResponse
import com.gondarsmartq.patient.data.models.UserResponse
import javax.inject.Inject

class RemoteAuthDataSource @Inject constructor(
    private val authApiService: AuthApiService,
) {
    suspend fun register(request: RegisterRequest): AppResult<UserResponse> = safeApiCall {
        authApiService.register(request)
    }

    suspend fun login(request: LoginRequest): AppResult<TokenPairResponse> = safeApiCall {
        authApiService.login(request)
    }

    suspend fun getMe(): AppResult<UserResponse> = safeApiCall {
        authApiService.getMe()
    }

    suspend fun logout(refreshToken: String): AppResult<MessageResponse> = safeApiCall {
        authApiService.logout(LogoutRequest(refreshToken))
    }
}
