package com.gondarsmartq.patient

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.navigation.compose.ComposeNavigator
import androidx.navigation.testing.TestNavHostController
import androidx.test.core.app.ApplicationProvider
import com.gondarsmartq.patient.core.navigation.GondarSmartQNavHost
import com.gondarsmartq.patient.core.navigation.ScreenRoute
import com.gondarsmartq.patient.core.ui.theme.GondarSmartQTheme
import com.gondarsmartq.patient.data.models.AppointmentStatus
import com.gondarsmartq.patient.data.models.ServiceType
import com.gondarsmartq.patient.data.models.UserResponse
import com.gondarsmartq.patient.data.models.UserRole
import com.gondarsmartq.patient.domain.models.Appointment
import com.gondarsmartq.patient.domain.models.AppointmentAuditLog
import com.gondarsmartq.patient.domain.models.AuthSessionState
import com.gondarsmartq.patient.domain.models.AvailableSlot
import com.gondarsmartq.patient.domain.models.Department
import com.gondarsmartq.patient.domain.models.Facility
import com.gondarsmartq.patient.domain.models.MedicalService
import com.gondarsmartq.patient.features.appointments.AppointmentDetailContent
import com.gondarsmartq.patient.features.appointments.AppointmentDetailUiState
import com.gondarsmartq.patient.features.appointments.BookAppointmentContent
import com.gondarsmartq.patient.features.appointments.BookAppointmentUiState
import com.gondarsmartq.patient.features.appointments.MyAppointmentsContent
import com.gondarsmartq.patient.features.appointments.MyAppointmentsUiState
import com.gondarsmartq.patient.features.authentication.LoginContent
import com.gondarsmartq.patient.features.authentication.LoginUiState
import com.gondarsmartq.patient.features.clinics.ClinicDirectoryContent
import com.gondarsmartq.patient.features.clinics.ClinicDirectoryUiState
import com.gondarsmartq.patient.features.clinics.FacilityDetailContent
import com.gondarsmartq.patient.features.clinics.FacilityDetailUiState
import com.gondarsmartq.patient.features.home.HomeContent
import com.gondarsmartq.patient.features.home.HomeUiState
import com.gondarsmartq.patient.features.onboarding.OnboardingContent
import com.gondarsmartq.patient.features.splash.SplashContent
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class GondarSmartQComposeUiTest {

    @get:Rule
    val composeRule = createAndroidComposeRule<HiltTestHostActivity>()

    private val samplePatient = UserResponse(
        id = "11111111-1111-1111-1111-111111111111",
        fullName = "Abebe Bikila",
        phoneNumber = "+251911223344",
        email = "abebe@example.com",
        role = UserRole.PATIENT,
        isActive = true,
        createdAt = "2026-11-30T08:00:00Z",
    )

    private val sampleFacility = Facility(
        "f1",
        "Gondar Poly Clinic",
        "Arada Subcity",
        "+251581110001",
        true,
        "2026-11-28T08:00:00Z",
        "2026-12-01T08:00:00Z",
    )

    private val sampleDepartment = Department(
        "d1",
        "f1",
        "Outpatient",
        "General OPD",
        true,
        "2026-11-28T08:00:00Z",
        "2026-12-01T08:00:00Z",
    )

    private fun sampleAppointment(status: AppointmentStatus) = Appointment(
        id = "appt-1",
        referenceNumber = "GSQ-20261205-001",
        patientId = "p1",
        patientName = "Abebe Bikila",
        facilityId = "f1",
        facilityName = "Gondar Poly Clinic",
        departmentId = "d1",
        departmentName = "Outpatient",
        serviceId = "s1",
        serviceName = "General Consultation",
        providerId = "pr1",
        providerName = "Dr. Mekonnen",
        scheduledAtUtc = "2026-12-05T06:00:00Z",
        scheduledEndAtUtc = "2026-12-05T06:20:00Z",
        scheduledAtClinic = "2026-12-05T09:00:00+03:00",
        patientNotes = null,
        status = status,
        cancellationReason = null,
        cancelledAt = null,
        checkedInAt = null,
        completedAt = null,
        createdAt = "2026-12-01T08:00:00Z",
        updatedAt = "2026-12-01T08:00:00Z",
        auditLogs = listOf(AppointmentAuditLog("l1", "BOOKED", null, status.name, null, "2026-12-01T08:00:00Z")),
    )

    @Test
    fun splashContent_rendersTitleAndSessionVerification() {
        composeRule.setContent {
            GondarSmartQTheme {
                SplashContent()
            }
        }
        composeRule.onNodeWithText("GondarSmartQ").assertIsDisplayed()
        composeRule.onNodeWithText("Verifying patient session...").assertIsDisplayed()
    }

    @Test
    fun onboardingContent_triggersGetStartedCallback() {
        var continued = false
        composeRule.setContent {
            GondarSmartQTheme {
                OnboardingContent(onContinue = { continued = true })
            }
        }
        composeRule.onNodeWithText("Smarter Clinic Visits Across Gondar").assertIsDisplayed()
        composeRule.onNodeWithText("Get Started").performClick()
        assertEquals(true, continued)
    }

    @Test
    fun loginContent_displaysSignInFields() {
        composeRule.setContent {
            GondarSmartQTheme {
                LoginContent(
                    state = LoginUiState(),
                    onIdentifierChange = {},
                    onPasswordChange = {},
                    onTogglePasswordVisibility = {},
                    onSubmit = {},
                    onNavigateToRegister = {},
                )
            }
        }
        composeRule.onNodeWithText("Patient Sign In").assertIsDisplayed()
        composeRule.onNodeWithText("Phone Number or Email").assertIsDisplayed()
        composeRule.onNodeWithText("Sign In").assertIsDisplayed()
    }

    @Test
    fun homeContent_displaysPatientWelcomeAndModules() {
        composeRule.setContent {
            GondarSmartQTheme {
                HomeContent(
                    state = HomeUiState(
                        activeBaseUrl = "http://10.0.2.2:8001/",
                        patient = samplePatient,
                    ),
                    onPingHealth = {},
                    onNavigateToDestination = {},
                )
            }
        }
        composeRule.onNodeWithText("Welcome, Abebe Bikila").assertIsDisplayed()
        listOf(
            "Find a Clinic",
            "Book Appointment",
            "My Appointments",
            "My Queue",
            "Waiting-Time Estimate",
            "Notifications",
            "Profile",
        ).forEach { title ->
            composeRule.onAllNodesWithText(title).onFirst().performScrollTo().assertIsDisplayed()
        }
    }

    @Test
    fun navHost_redirectsProtectedRouteToLoginWhenSessionUnauthenticated() {
        val navController = TestNavHostController(ApplicationProvider.getApplicationContext()).apply {
            navigatorProvider.addNavigator(ComposeNavigator())
        }
        composeRule.setContent {
            GondarSmartQTheme {
                GondarSmartQNavHost(
                    navController = navController,
                    startDestination = ScreenRoute.Home.route,
                    sessionStateOverride = AuthSessionState.Unauthenticated("Signed out"),
                )
            }
        }
        composeRule.waitForIdle()
        assertEquals(ScreenRoute.Login.route, navController.currentDestination?.route)
    }

    @Test
    fun clinicDirectoryContent_rendersRealFields() {
        composeRule.setContent {
            GondarSmartQTheme {
                ClinicDirectoryContent(
                    state = ClinicDirectoryUiState(
                        facilities = listOf(sampleFacility),
                        total = 1,
                        isLoading = false,
                        isFromCache = true,
                    ),
                    onSearchQueryChange = {},
                    onRefresh = {},
                    onRetry = {},
                    onLoadMore = {},
                    onSelectFacility = {},
                    onNavigateBack = {},
                )
            }
        }
        composeRule.onNodeWithText("Gondar Poly Clinic").assertIsDisplayed()
        composeRule.onNodeWithText("Arada Subcity").assertIsDisplayed()
    }

    @Test
    fun facilityDetailContent_rendersDepartments() {
        composeRule.setContent {
            GondarSmartQTheme {
                FacilityDetailContent(
                    state = FacilityDetailUiState(
                        facility = sampleFacility,
                        departments = listOf(sampleDepartment),
                        departmentTotal = 1,
                        isLoading = false,
                    ),
                    onRetry = {},
                    onNavigateBack = {},
                    onBrowseDepartments = {},
                    onBrowseFacilityServices = {},
                    onSelectDepartment = {},
                    onSelectService = {},
                )
            }
        }
        composeRule.onNodeWithText("Outpatient").performScrollTo().assertIsDisplayed()
    }

    @Test
    fun myAppointmentsContent_rendersBookedAppointmentCard() {
        val bookedAppt = sampleAppointment(AppointmentStatus.BOOKED)
        composeRule.setContent {
            GondarSmartQTheme {
                MyAppointmentsContent(
                    state = MyAppointmentsUiState(
                        isLoading = false,
                        appointments = listOf(bookedAppt),
                        total = 1,
                    ),
                    onNavigateBack = {},
                    onBookAppointment = {},
                    onSelectStatus = {},
                    onRefresh = {},
                    onRetry = {},
                    onLoadMore = {},
                    onSelectAppointment = {},
                )
            }
        }
        composeRule.onNodeWithText("GSQ-20261205-001").assertIsDisplayed()
        composeRule.onNodeWithText("General Consultation").assertIsDisplayed()
    }

    @Test
    fun appointmentDetailContent_showsActionsWhenBooked() {
        val bookedAppt = sampleAppointment(AppointmentStatus.BOOKED)
        composeRule.setContent {
            GondarSmartQTheme {
                AppointmentDetailContent(
                    state = AppointmentDetailUiState(
                        isLoading = false,
                        appointment = bookedAppt,
                    ),
                    onNavigateBack = {},
                    onRetry = {},
                    onOpenCancelDialog = {},
                    onCancelReasonChange = {},
                    onConfirmCancel = {},
                    onDismissCancelDialog = {},
                    onOpenRescheduleDialog = {},
                    onSelectRescheduleDate = {},
                    onSelectRescheduleProviderFilter = {},
                    onSelectRescheduleSlot = {},
                    onRescheduleReasonChange = {},
                    onRefreshRescheduleSlots = {},
                    onConfirmReschedule = {},
                    onDismissRescheduleDialog = {},
                )
            }
        }
        composeRule.onNodeWithText("Reschedule Appointment").performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("Cancel Appointment").performScrollTo().assertIsDisplayed()
    }

    @Test
    fun appointmentDetailContent_hidesActionsWhenCompleted() {
        val completedAppt = sampleAppointment(AppointmentStatus.COMPLETED)
        composeRule.setContent {
            GondarSmartQTheme {
                AppointmentDetailContent(
                    state = AppointmentDetailUiState(
                        isLoading = false,
                        appointment = completedAppt,
                    ),
                    onNavigateBack = {},
                    onRetry = {},
                    onOpenCancelDialog = {},
                    onCancelReasonChange = {},
                    onConfirmCancel = {},
                    onDismissCancelDialog = {},
                    onOpenRescheduleDialog = {},
                    onSelectRescheduleDate = {},
                    onSelectRescheduleProviderFilter = {},
                    onSelectRescheduleSlot = {},
                    onRescheduleReasonChange = {},
                    onRefreshRescheduleSlots = {},
                    onConfirmReschedule = {},
                    onDismissRescheduleDialog = {},
                )
            }
        }
        composeRule.onNodeWithText("Status Locked").performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("Reschedule Appointment").assertDoesNotExist()
        composeRule.onNodeWithText("Cancel Appointment").assertDoesNotExist()
    }

    @Test
    fun bookAppointmentContent_showsSlotsAndConfirmButtonWhenSelected() {
        val service = MedicalService("s1", "d1", "General Consultation", ServiceType.GENERAL, 20.0, true, "2026-11-28T08:00:00Z", "2026-12-01T08:00:00Z")
        val slot = AvailableSlot("pr1", "Dr. Mekonnen", "d1", "f1", "2026-12-05T09:00:00+03:00", "2026-12-05T09:20:00+03:00", "2026-12-05T06:00:00Z", 20)

        composeRule.setContent {
            GondarSmartQTheme {
                BookAppointmentContent(
                    state = BookAppointmentUiState(
                        isInitialLoading = false,
                        facilities = listOf(sampleFacility),
                        selectedFacility = sampleFacility,
                        departments = listOf(sampleDepartment),
                        selectedDepartment = sampleDepartment,
                        services = listOf(service),
                        selectedService = service,
                        availableSlots = listOf(slot),
                        selectedSlot = slot,
                    ),
                    onNavigateBack = {},
                    onRetryInitial = {},
                    onSelectFacility = {},
                    onSelectDepartment = {},
                    onSelectService = {},
                    onSelectDate = {},
                    onSelectProviderFilter = {},
                    onSelectSlot = {},
                    onRefreshSlots = {},
                    onPatientNotesChange = {},
                    onSubmitBooking = {},
                    onOpenAppointmentDetails = {},
                    onViewMyAppointments = {},
                    onBookAnother = {},
                )
            }
        }
        composeRule.onAllNodesWithText("Dr. Mekonnen").onFirst().performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("Confirm Appointment").performScrollTo().assertIsDisplayed()
    }
}
