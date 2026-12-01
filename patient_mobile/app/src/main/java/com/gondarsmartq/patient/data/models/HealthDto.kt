package com.gondarsmartq.patient.data.models

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class HealthResponse(
    @SerialName("status") val status: String,
    @SerialName("service") val service: String,
    @SerialName("version") val version: String,
    @SerialName("environment") val environment: String,
    @SerialName("database") val database: String,
)
