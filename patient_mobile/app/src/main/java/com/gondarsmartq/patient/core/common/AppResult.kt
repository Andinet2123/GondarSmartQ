package com.gondarsmartq.patient.core.common

sealed interface AppResult<out T> {
    data class Success<T>(val data: T) : AppResult<T>
    data class Error(val error: AppError) : AppResult<Nothing>
}

sealed class AppError(open val userMessage: String) {
    data class NetworkError(
        override val userMessage: String = "Unable to reach the GondarSmartQ server. Check your connection.",
    ) : AppError(userMessage)

    data class HttpError(
        val statusCode: Int,
        override val userMessage: String,
        val fieldErrors: List<String> = emptyList(),
    ) : AppError(userMessage)

    data class SerializationError(
        override val userMessage: String = "Received an unexpected response format from the server.",
    ) : AppError(userMessage)

    data class UnexpectedError(
        override val userMessage: String = "An unexpected application error occurred.",
    ) : AppError(userMessage)
}
