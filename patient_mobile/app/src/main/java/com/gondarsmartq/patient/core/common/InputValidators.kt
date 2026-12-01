package com.gondarsmartq.patient.core.common

object InputValidators {

    private val PHONE_STRIP_REGEX = Regex("[\\s\\-().]+")
    private val ETH_LOCAL_PHONE_REGEX = Regex("^0[1-9]\\d{8}$")
    private val ETH_INTL_NO_PLUS_REGEX = Regex("^251[1-9]\\d{8}$")
    private val E164_REGEX = Regex("^\\+[1-9]\\d{8,14}$")
    private val EMAIL_REGEX = Regex("^[A-Za-z0-9+_.-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$")

    fun normalizeFullName(name: String): String =
        name.trim().split(Regex("\\s+")).filter { it.isNotEmpty() }.joinToString(" ")

    fun validateFullName(name: String): String? {
        val cleaned = normalizeFullName(name)
        return when {
            cleaned.isEmpty() -> "Full name is required."
            cleaned.length < 2 -> "Full name must contain at least 2 characters."
            cleaned.length > 150 -> "Full name must not exceed 150 characters."
            else -> null
        }
    }

    /**
     * Matches backend app/core/security.py: accepts Ethiopian 09.../058... (10 digits),
     * 251... (12 digits), or E.164 +... (9..15 digits).
     */
    fun validatePhoneNumber(phone: String): String? {
        val trimmed = phone.trim()
        val cleaned = PHONE_STRIP_REGEX.replace(trimmed, "")
        return when {
            cleaned.isEmpty() -> "Phone number is required."
            trimmed.length < 9 || trimmed.length > 25 ->
                "Phone number must be between 9 and 25 characters."
            !ETH_LOCAL_PHONE_REGEX.matches(cleaned) &&
                !ETH_INTL_NO_PLUS_REGEX.matches(cleaned) &&
                !E164_REGEX.matches(cleaned) ->
                "Enter a valid Ethiopian (e.g. 0912345678 or +251912345678) or E.164 phone number."
            else -> null
        }
    }

    fun normalizeEthiopianPhone(phone: String): String {
        val cleaned = PHONE_STRIP_REGEX.replace(phone.trim(), "")
        return when {
            ETH_LOCAL_PHONE_REGEX.matches(cleaned) -> "+251${cleaned.drop(1)}"
            ETH_INTL_NO_PLUS_REGEX.matches(cleaned) -> "+$cleaned"
            else -> cleaned
        }
    }

    fun validateLoginIdentifier(identifier: String): String? {
        val trimmed = identifier.trim()
        return when {
            trimmed.isEmpty() -> "Phone number or email is required."
            trimmed.length < 3 -> "Enter at least 3 characters."
            trimmed.length > 255 -> "Identifier must not exceed 255 characters."
            trimmed.contains("@") -> {
                if (EMAIL_REGEX.matches(trimmed)) null else "Enter a valid email address."
            }
            else -> validatePhoneNumber(trimmed)
        }
    }

    fun normalizeLoginIdentifier(identifier: String): String {
        val trimmed = identifier.trim()
        return if (trimmed.contains("@")) {
            trimmed.lowercase()
        } else {
            normalizeEthiopianPhone(trimmed)
        }
    }

    fun validateOptionalEmail(email: String): String? {
        val trimmed = email.trim()
        if (trimmed.isEmpty()) return null
        return if (EMAIL_REGEX.matches(trimmed)) null else "Enter a valid email address."
    }

    fun normalizeOptionalEmail(email: String): String? {
        val trimmed = email.trim().lowercase()
        return trimmed.takeIf { it.isNotEmpty() }
    }

    /** Matches backend validate_password_complexity: 8..128 chars, >= 1 letter and >= 1 digit. */
    fun validatePassword(password: String): String? = when {
        password.isEmpty() -> "Password is required."
        password.length < AppConstants.MIN_PASSWORD_LENGTH ->
            "Password must be at least ${AppConstants.MIN_PASSWORD_LENGTH} characters long."
        password.length > 128 -> "Password must not exceed 128 characters."
        !password.any { it.isLetter() } || !password.any { it.isDigit() } ->
            "Password must contain at least one letter and one digit."
        else -> null
    }

    fun validateLoginPassword(password: String): String? = when {
        password.isEmpty() -> "Password is required."
        password.length > 128 -> "Password must not exceed 128 characters."
        else -> null
    }

    fun validatePasswordConfirm(password: String, confirm: String): String? = when {
        confirm.isEmpty() -> "Please confirm your password."
        password != confirm -> "Password and password confirmation do not match."
        else -> null
    }
}
