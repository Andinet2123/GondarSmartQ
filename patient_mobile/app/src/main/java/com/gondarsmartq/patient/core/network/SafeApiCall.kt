package com.gondarsmartq.patient.core.network

import com.gondarsmartq.patient.core.common.AppError
import com.gondarsmartq.patient.core.common.AppResult
import kotlinx.serialization.SerializationException
import retrofit2.HttpException
import java.io.IOException

suspend inline fun <T> safeApiCall(crossinline block: suspend () -> T): AppResult<T> {
    return try {
        AppResult.Success(block())
    } catch (e: HttpException) {
        val body = runCatching { e.response()?.errorBody()?.string() }.getOrNull()
        AppResult.Error(ApiErrorParser.parseHttpError(e.code(), body))
    } catch (_: IOException) {
        AppResult.Error(AppError.NetworkError())
    } catch (_: SerializationException) {
        AppResult.Error(AppError.SerializationError())
    } catch (_: Exception) {
        AppResult.Error(AppError.UnexpectedError())
    }
}
