package com.gondarsmartq.patient.data.models

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
enum class UserRole {
    @SerialName("PATIENT")
    PATIENT,

    @SerialName("STAFF")
    STAFF,

    @SerialName("PROVIDER")
    PROVIDER,

    @SerialName("ADMIN")
    ADMIN,
}

@Serializable
data class UserResponse(
    @SerialName("id") val id: String,
    @SerialName("full_name") val fullName: String,
    @SerialName("phone_number") val phoneNumber: String,
    @SerialName("email") val email: String? = null,
    @SerialName("role") val role: UserRole,
    @SerialName("is_active") val isActive: Boolean,
    @SerialName("created_at") val createdAt: String,
)

@Serializable
data class LoginRequest(
    @SerialName("identifier") val identifier: String,
    @SerialName("password") val password: String,
)

@Serializable
data class RegisterRequest(
    @SerialName("full_name") val fullName: String,
    @SerialName("phone_number") val phoneNumber: String,
    @SerialName("email") val email: String? = null,
    @SerialName("password") val password: String,
    @SerialName("password_confirm") val passwordConfirm: String,
)

@Serializable
data class RefreshRequest(
    @SerialName("refresh_token") val refreshToken: String,
)

@Serializable
data class LogoutRequest(
    @SerialName("refresh_token") val refreshToken: String,
)

@Serializable
data class ChangePasswordRequest(
    @SerialName("current_password") val currentPassword: String,
    @SerialName("new_password") val newPassword: String,
    @SerialName("new_password_confirm") val newPasswordConfirm: String,
)

@Serializable
data class TokenPairResponse(
    @SerialName("access_token") val accessToken: String,
    @SerialName("refresh_token") val refreshToken: String,
    @SerialName("token_type") val tokenType: String = "bearer",
    @SerialName("expires_in") val expiresIn: Int,
    @SerialName("user") val user: UserResponse,
)

@Serializable
data class MessageResponse(
    @SerialName("detail") val detail: String,
)
