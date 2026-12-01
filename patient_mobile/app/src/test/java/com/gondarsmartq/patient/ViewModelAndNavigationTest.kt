package com.gondarsmartq.patient

import com.gondarsmartq.patient.core.common.AppError
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.navigation.ScreenRoute
import com.gondarsmartq.patient.core.network.ApiBaseUrlHolder
import com.gondarsmartq.patient.data.models.UserResponse
import com.gondarsmartq.patient.data.models.UserRole
import com.gondarsmartq.patient.domain.models.AuthSessionState
import com.gondarsmartq.patient.domain.models.HealthStatusSnapshot
import com.gondarsmartq.patient.domain.models.LogoutResult
import com.gondarsmartq.patient.domain.repositories.AuthRepository
import com.gondarsmartq.patient.domain.repositories.PreferencesRepository
import com.gondarsmartq.patient.domain.repositories.SystemHealthRepository
import com.gondarsmartq.patient.domain.usecases.CheckBackendHealthUseCase
import com.gondarsmartq.patient.domain.usecases.LoginPatientUseCase
import com.gondarsmartq.patient.domain.usecases.LogoutPatientUseCase
import com.gondarsmartq.patient.domain.usecases.ObserveOnboardingCompletedUseCase
import com.gondarsmartq.patient.domain.usecases.RegisterPatientUseCase
import com.gondarsmartq.patient.domain.usecases.RestoreSessionUseCase
import com.gondarsmartq.patient.features.authentication.AuthViewModel
import com.gondarsmartq.patient.features.home.BackendConnectivityState
import com.gondarsmartq.patient.features.home.HomeViewModel
import com.gondarsmartq.patient.features.profile.ProfileViewModel
import com.gondarsmartq.patient.features.splash.SplashUiState
import com.gondarsmartq.patient.features.splash.SplashViewModel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

private val SAMPLE_PATIENT = UserResponse(
    id = "11111111-1111-1111-1111-111111111111",
    fullName = "Abebe Bikila",
    phoneNumber = "+251911223344",
    email = "abebe@example.com",
    role = UserRole.PATIENT,
    isActive = true,
    createdAt = "2026-11-30T08:00:00Z",
)

private class FakeSystemHealthRepository(
    var nextResult: AppResult<HealthStatusSnapshot>,
) : SystemHealthRepository {
    override suspend fun checkBackendHealth(): AppResult<HealthStatusSnapshot> = nextResult
}

private class FakePreferencesRepository(
    onboardingDone: Boolean = true,
) : PreferencesRepository {
    private val onboarding = MutableStateFlow(onboardingDone)
    private val baseUrl = MutableStateFlow<String?>(null)
    override fun observeOnboardingCompleted(): Flow<Boolean> = onboarding
    override fun observeDebugServerBaseUrl(): Flow<String?> = baseUrl
    override suspend fun markOnboardingCompleted() { onboarding.value = true }
    override suspend fun saveDebugServerBaseUrl(url: String?) { baseUrl.value = url }
}

private class FakeAuthRepository : AuthRepository {
    private val _sessionState = MutableStateFlow<AuthSessionState>(AuthSessionState.Initializing)
    override val sessionState: StateFlow<AuthSessionState> = _sessionState

    private val _pendingLogin = MutableStateFlow<String?>(null)
    override val pendingLoginIdentifier: StateFlow<String?> = _pendingLogin

    var nextRegisterResult: AppResult<UserResponse> = AppResult.Success(SAMPLE_PATIENT)
    var nextLoginResult: AppResult<UserResponse> = AppResult.Success(SAMPLE_PATIENT)
    var nextRestoreState: AuthSessionState = AuthSessionState.Unauthenticated()
    var logoutCalls = 0

    override suspend fun register(
        fullName: String,
        phoneNumber: String,
        email: String?,
        password: String,
        passwordConfirm: String,
    ): AppResult<UserResponse> {
        if (nextRegisterResult is AppResult.Success) {
            _pendingLogin.value = "+251911223344"
            _sessionState.value = AuthSessionState.Unauthenticated("Account created. Please sign in.")
        }
        return nextRegisterResult
    }

    override suspend fun login(identifier: String, password: String): AppResult<UserResponse> {
        if (nextLoginResult is AppResult.Success) {
            _sessionState.value = AuthSessionState.Authenticated(SAMPLE_PATIENT)
        }
        return nextLoginResult
    }

    override suspend fun restoreSession(): AuthSessionState {
        _sessionState.value = nextRestoreState
        return nextRestoreState
    }

    override suspend fun logout(): LogoutResult {
        logoutCalls++
        _sessionState.value = AuthSessionState.Unauthenticated("Signed out.")
        return LogoutResult(serverSessionRevoked = true, noticeMessage = "Signed out.")
    }

    override fun consumeSessionNotice() {
        val current = _sessionState.value
        if (current is AuthSessionState.Unauthenticated) {
            _sessionState.value = AuthSessionState.Unauthenticated(null)
        }
    }

    override fun clearPendingLoginIdentifier() {
        _pendingLogin.value = null
    }
}

class ViewModelAndNavigationTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `ScreenRoute defines all required patient destinations and protects clinic and service routes`() {
        val routes = ScreenRoute.allRoutes
        assertTrue(
            routes.containsAll(
                listOf(
                    "splash",
                    "onboarding",
                    "login",
                    "register",
                    "home",
                    "clinics",
                    "clinics/{facilityId}",
                    "clinics/{facilityId}/departments",
                    "services?facilityId={facilityId}&departmentId={departmentId}",
                    "services/{serviceId}",
                    "appointments",
                    "appointments/{appointmentId}",
                    "book_appointment?facilityId={facilityId}&departmentId={departmentId}&serviceId={serviceId}",
                    "queue_status",
                    "wait_time_estimate",
                    "notifications",
                    "profile",
                ),
            ),
        )

        assertEquals("clinics/fac-123", ScreenRoute.FacilityDetails.createRoute("fac-123"))
        assertEquals("clinics/fac-123/departments", ScreenRoute.FacilityDepartments.createRoute("fac-123"))
        assertEquals("services?facilityId=fac-1&departmentId=dept-2", ScreenRoute.ServiceCatalog.createRoute("fac-1", "dept-2"))
        assertEquals("services/svc-9", ScreenRoute.ServiceDetails.createRoute("svc-9"))
        assertEquals("appointments/appt-42", ScreenRoute.AppointmentDetails.createRoute("appt-42"))
        assertEquals("book_appointment", ScreenRoute.BookAppointment.createRoute())
        assertEquals(
            "book_appointment?facilityId=fac-1&departmentId=dept-2&serviceId=svc-3",
            ScreenRoute.BookAppointment.createRoute("fac-1", "dept-2", "svc-3"),
        )

        assertTrue(ScreenRoute.isProtectedRoute("home"))
        assertTrue(ScreenRoute.isProtectedRoute("clinics"))
        assertTrue(ScreenRoute.isProtectedRoute("clinics/fac-1"))
        assertTrue(ScreenRoute.isProtectedRoute("services/svc-9"))
        assertTrue(ScreenRoute.isProtectedRoute("appointments"))
        assertTrue(ScreenRoute.isProtectedRoute("appointments/appt-42"))
        assertTrue(ScreenRoute.isProtectedRoute(ScreenRoute.BookAppointment.route))
        assertTrue(ScreenRoute.isProtectedRoute("book_appointment"))
        assertFalse(ScreenRoute.isProtectedRoute("login"))
        assertFalse(ScreenRoute.isProtectedRoute("register"))
        assertFalse(ScreenRoute.isProtectedRoute("splash"))
    }

    @Test
    fun `AuthViewModel handles validation, login errors, and successful patient login`() {
        val authRepo = FakeAuthRepository()
        val vm = AuthViewModel(
            loginPatient = LoginPatientUseCase(authRepo),
            registerPatient = RegisterPatientUseCase(authRepo),
            authRepository = authRepo,
        )

        var navigated = false
        vm.submitLogin { navigated = true }
        assertNotNull(vm.loginState.value.identifierError)
        assertNotNull(vm.loginState.value.passwordError)
        assertFalse(navigated)

        authRepo.nextLoginResult = AppResult.Error(AppError.HttpError(401, "Invalid credentials."))
        vm.onLoginIdentifierChange("0911223344")
        vm.onLoginPasswordChange("WrongPass1")
        vm.submitLogin { navigated = true }
        assertEquals("Invalid credentials.", vm.loginState.value.submitError)
        assertFalse(navigated)

        authRepo.nextLoginResult = AppResult.Success(SAMPLE_PATIENT)
        vm.onLoginPasswordChange("TestPass123")
        vm.submitLogin { navigated = true }
        assertTrue(navigated)
        assertNull(vm.loginState.value.submitError)
        assertEquals("", vm.loginState.value.password)
    }

    @Test
    fun `SplashViewModel routes authenticated, unauthenticated, and server unavailable states properly`() {
        val authRepo = FakeAuthRepository()
        val prefs = FakePreferencesRepository(onboardingDone = true)

        authRepo.nextRestoreState = AuthSessionState.Authenticated(SAMPLE_PATIENT)
        val authedSplash = SplashViewModel(
            restoreSession = RestoreSessionUseCase(authRepo),
            observeOnboardingCompleted = ObserveOnboardingCompletedUseCase(prefs),
            logoutPatient = LogoutPatientUseCase(authRepo),
            authRepository = authRepo,
        )
        assertEquals(SplashUiState.Navigate(ScreenRoute.Home.route), authedSplash.uiState.value)

        authRepo.nextRestoreState = AuthSessionState.ServerUnavailable("Connection refused")
        val offlineSplash = SplashViewModel(
            restoreSession = RestoreSessionUseCase(authRepo),
            observeOnboardingCompleted = ObserveOnboardingCompletedUseCase(prefs),
            logoutPatient = LogoutPatientUseCase(authRepo),
            authRepository = authRepo,
        )
        assertTrue(offlineSplash.uiState.value is SplashUiState.ServerUnavailable)

        offlineSplash.signOutLocallyAndGoToLogin()
        assertEquals(1, authRepo.logoutCalls)
        assertEquals(SplashUiState.Navigate(ScreenRoute.Login.route), offlineSplash.uiState.value)
    }

    @Test
    fun `HomeViewModel and ProfileViewModel reflect patient session and trigger logout`() {
        val healthRepo = FakeSystemHealthRepository(
            AppResult.Success(
                HealthStatusSnapshot(
                    isConnected = true,
                    databaseStatus = "connected",
                    environment = "development",
                    version = "0.1.0",
                ),
            ),
        )
        val authRepo = FakeAuthRepository()
        authRepo.nextLoginResult = AppResult.Success(SAMPLE_PATIENT)

        val homeVm = HomeViewModel(
            checkBackendHealth = CheckBackendHealthUseCase(healthRepo),
            baseUrlHolder = ApiBaseUrlHolder(),
            authRepository = authRepo,
        )
        assertEquals(BackendConnectivityState.Idle, homeVm.uiState.value.connectivityState)
        homeVm.pingBackendHealth()
        assertTrue(homeVm.uiState.value.connectivityState is BackendConnectivityState.Connected)

        val profileVm = ProfileViewModel(
            preferencesRepository = FakePreferencesRepository(),
            baseUrlHolder = ApiBaseUrlHolder(),
            authRepository = authRepo,
            logoutPatient = LogoutPatientUseCase(authRepo),
        )
        var loggedOut = false
        profileVm.logout { loggedOut = true }
        assertTrue(loggedOut)
        assertEquals(1, authRepo.logoutCalls)
        assertTrue(authRepo.sessionState.value is AuthSessionState.Unauthenticated)
    }
}
