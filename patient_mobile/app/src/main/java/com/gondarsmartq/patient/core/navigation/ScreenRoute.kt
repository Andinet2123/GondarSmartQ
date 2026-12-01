package com.gondarsmartq.patient.core.navigation

import java.net.URLEncoder
import java.nio.charset.StandardCharsets

/**
 * Canonical navigation routes for the GondarSmartQ patient Android application.
 */
sealed class ScreenRoute(val route: String) {
    data object Splash : ScreenRoute("splash")
    data object Onboarding : ScreenRoute("onboarding")
    data object Login : ScreenRoute("login")
    data object Register : ScreenRoute("register")
    data object Home : ScreenRoute("home")
    data object Clinics : ScreenRoute("clinics")
    data object FacilityDetails : ScreenRoute("clinics/{$ARG_FACILITY_ID}") {
        fun createRoute(facilityId: String): String = "clinics/${encodeSegment(facilityId)}"
    }
    data object FacilityDepartments : ScreenRoute("clinics/{$ARG_FACILITY_ID}/departments") {
        fun createRoute(facilityId: String): String =
            "clinics/${encodeSegment(facilityId)}/departments"
    }
    data object ServiceCatalog : ScreenRoute(
        "services?$ARG_FACILITY_ID={$ARG_FACILITY_ID}&$ARG_DEPARTMENT_ID={$ARG_DEPARTMENT_ID}",
    ) {
        fun createRoute(facilityId: String? = null, departmentId: String? = null): String {
            val params = buildList {
                if (!facilityId.isNullOrBlank()) {
                    add("$ARG_FACILITY_ID=${encodeSegment(facilityId)}")
                }
                if (!departmentId.isNullOrBlank()) {
                    add("$ARG_DEPARTMENT_ID=${encodeSegment(departmentId)}")
                }
            }
            return if (params.isEmpty()) "services" else "services?${params.joinToString("&")}"
        }
    }
    data object ServiceDetails : ScreenRoute("services/{$ARG_SERVICE_ID}") {
        fun createRoute(serviceId: String): String = "services/${encodeSegment(serviceId)}"
    }
    data object Appointments : ScreenRoute("appointments")
    data object AppointmentDetails : ScreenRoute("appointments/{$ARG_APPOINTMENT_ID}") {
        fun createRoute(appointmentId: String): String =
            "appointments/${encodeSegment(appointmentId)}"
    }
    data object BookAppointment : ScreenRoute(
        "book_appointment?$ARG_FACILITY_ID={$ARG_FACILITY_ID}&$ARG_DEPARTMENT_ID={$ARG_DEPARTMENT_ID}&$ARG_SERVICE_ID={$ARG_SERVICE_ID}",
    ) {
        fun createRoute(
            facilityId: String? = null,
            departmentId: String? = null,
            serviceId: String? = null,
        ): String {
            val params = buildList {
                if (!facilityId.isNullOrBlank()) {
                    add("$ARG_FACILITY_ID=${encodeSegment(facilityId)}")
                }
                if (!departmentId.isNullOrBlank()) {
                    add("$ARG_DEPARTMENT_ID=${encodeSegment(departmentId)}")
                }
                if (!serviceId.isNullOrBlank()) {
                    add("$ARG_SERVICE_ID=${encodeSegment(serviceId)}")
                }
            }
            return if (params.isEmpty()) {
                "book_appointment"
            } else {
                "book_appointment?${params.joinToString("&")}"
            }
        }
    }
    data object QueueStatus : ScreenRoute("queue_status")
    data object WaitTimeEstimate : ScreenRoute("wait_time_estimate")
    data object Notifications : ScreenRoute("notifications")
    data object Profile : ScreenRoute("profile")

    companion object {
        const val ARG_FACILITY_ID = "facilityId"
        const val ARG_DEPARTMENT_ID = "departmentId"
        const val ARG_SERVICE_ID = "serviceId"
        const val ARG_APPOINTMENT_ID = "appointmentId"

        private fun encodeSegment(value: String): String =
            URLEncoder.encode(value, StandardCharsets.UTF_8.name())

        val allRoutes: List<String> by lazy {
            listOf(
                Splash.route,
                Onboarding.route,
                Login.route,
                Register.route,
                Home.route,
                Clinics.route,
                FacilityDetails.route,
                FacilityDepartments.route,
                ServiceCatalog.route,
                ServiceDetails.route,
                Appointments.route,
                AppointmentDetails.route,
                BookAppointment.route,
                QueueStatus.route,
                WaitTimeEstimate.route,
                Notifications.route,
                Profile.route,
            )
        }

        fun isProtectedRoute(route: String?): Boolean {
            if (route.isNullOrBlank()) return false
            return route == Home.route ||
                route == QueueStatus.route ||
                route == WaitTimeEstimate.route ||
                route == Notifications.route ||
                route == Profile.route ||
                route.startsWith("clinics") ||
                route.startsWith("services") ||
                route.startsWith("appointments") ||
                route.startsWith("book_appointment")
        }
    }
}
