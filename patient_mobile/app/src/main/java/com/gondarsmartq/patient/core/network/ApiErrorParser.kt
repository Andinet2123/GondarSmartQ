package com.gondarsmartq.patient.core.network

import com.gondarsmartq.patient.core.common.AppError
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonPrimitive

/**
 * Parses FastAPI error payloads safely across string details and Pydantic v2 validation arrays.
 */
object ApiErrorParser {

    private val lenientJson = Json { ignoreUnknownKeys = true }

    fun parseHttpError(statusCode: Int, rawBody: String?): AppError.HttpError {
        if (rawBody.isNullOrBlank()) {
            return AppError.HttpError(
                statusCode = statusCode,
                userMessage = defaultStatusMessage(statusCode),
            )
        }

        return runCatching {
            val element = lenientJson.parseToJsonElement(rawBody)
            if (element !is JsonObject) {
                return AppError.HttpError(statusCode, defaultStatusMessage(statusCode))
            }

            val detailElement = element["detail"]
            when (detailElement) {
                is JsonPrimitive -> {
                    val message = detailElement.contentOrNull?.takeIf { it.isNotBlank() }
                        ?: defaultStatusMessage(statusCode)
                    AppError.HttpError(statusCode = statusCode, userMessage = message)
                }

                is JsonArray -> {
                    val fieldMessages = detailElement.mapNotNull { item ->
                        if (item !is JsonObject) return@mapNotNull null
                        val msg = item["msg"]?.jsonPrimitive?.contentOrNull
                        val locParts = (item["loc"] as? JsonArray)
                            ?.mapNotNull { it.jsonPrimitive.contentOrNull }
                            ?.filterNot { it == "body" }
                        if (!msg.isNullOrBlank()) {
                            if (!locParts.isNullOrEmpty()) {
                                "${locParts.joinToString(".")}: $msg"
                            } else {
                                msg
                            }
                        } else {
                            null
                        }
                    }
                    AppError.HttpError(
                        statusCode = statusCode,
                        userMessage = fieldMessages.firstOrNull() ?: defaultStatusMessage(statusCode),
                        fieldErrors = fieldMessages,
                    )
                }

                else -> AppError.HttpError(statusCode, defaultStatusMessage(statusCode))
            }
        }.getOrElse {
            AppError.HttpError(statusCode = statusCode, userMessage = defaultStatusMessage(statusCode))
        }
    }

    private fun defaultStatusMessage(statusCode: Int): String = when (statusCode) {
        400 -> "The request could not be processed. Please review your input."
        401 -> "Authentication is required or your session has expired."
        403 -> "You do not have permission to access this resource."
        404 -> "The requested clinic record or endpoint was not found."
        409 -> "This action conflicts with the current record state."
        422 -> "One or more entered values failed validation."
        429 -> "Too many requests sent. Please wait a moment and try again."
        in 500..599 -> "The GondarSmartQ server encountered an internal error."
        else -> "Request failed with HTTP status $statusCode."
    }
}
