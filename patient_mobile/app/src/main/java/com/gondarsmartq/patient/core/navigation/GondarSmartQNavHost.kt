package com.gondarsmartq.patient.core.navigation

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.gondarsmartq.patient.domain.models.AuthSessionState
import com.gondarsmartq.patient.domain.repositories.AuthRepository
import com.gondarsmartq.patient.features.appointments.AppointmentDetailScreen
import com.gondarsmartq.patient.features.appointments.BookAppointmentScreen
import com.gondarsmartq.patient.features.appointments.MyAppointmentsScreen
import com.gondarsmartq.patient.features.authentication.LoginScreen
import com.gondarsmartq.patient.features.authentication.RegisterScreen
import com.gondarsmartq.patient.features.clinics.ClinicDirectoryScreen
import com.gondarsmartq.patient.features.clinics.DepartmentListScreen
import com.gondarsmartq.patient.features.clinics.FacilityDetailScreen
import com.gondarsmartq.patient.features.clinics.ServiceDetailScreen
import com.gondarsmartq.patient.features.clinics.ServiceListScreen
import com.gondarsmartq.patient.features.home.HomeScreen
import com.gondarsmartq.patient.features.notifications.NotificationsPlaceholderScreen
import com.gondarsmartq.patient.features.onboarding.OnboardingScreen
import com.gondarsmartq.patient.features.profile.ProfilePlaceholderScreen
import com.gondarsmartq.patient.features.queue.QueueStatusPlaceholderScreen
import com.gondarsmartq.patient.features.queue.WaitTimeEstimatePlaceholderScreen
import com.gondarsmartq.patient.features.splash.SplashScreen
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.StateFlow
import javax.inject.Inject

@HiltViewModel
class SessionNavViewModel @Inject constructor(
    authRepository: AuthRepository,
) : ViewModel() {
    val sessionState: StateFlow<AuthSessionState> = authRepository.sessionState
}

@Composable
fun GondarSmartQNavHost(
    navController: NavHostController = rememberNavController(),
    startDestination: String = ScreenRoute.Splash.route,
    sessionStateOverride: AuthSessionState? = null,
) {
    val resolvedSessionState: AuthSessionState = if (sessionStateOverride != null) {
        sessionStateOverride
    } else {
        val navVm: SessionNavViewModel = hiltViewModel()
        val collected by navVm.sessionState.collectAsStateWithLifecycle()
        collected
    }

    val backStackEntry by navController.currentBackStackEntryAsState()
    val currentRoute = backStackEntry?.destination?.route

    // Guarantee no authenticated screen remains accessible once session becomes Unauthenticated
    LaunchedEffect(resolvedSessionState, currentRoute) {
        if (resolvedSessionState is AuthSessionState.Unauthenticated &&
            ScreenRoute.isProtectedRoute(currentRoute)
        ) {
            navController.navigate(ScreenRoute.Login.route) {
                popUpTo(navController.graph.id) { inclusive = true }
                launchSingleTop = true
            }
        }
    }

    NavHost(
        navController = navController,
        startDestination = startDestination,
    ) {
        composable(ScreenRoute.Splash.route) {
            SplashScreen(
                onNavigateNext = { targetRoute ->
                    navController.navigate(targetRoute) {
                        popUpTo(ScreenRoute.Splash.route) { inclusive = true }
                    }
                },
            )
        }

        composable(ScreenRoute.Onboarding.route) {
            OnboardingScreen(
                onFinished = {
                    navController.navigate(ScreenRoute.Login.route) {
                        popUpTo(ScreenRoute.Onboarding.route) { inclusive = true }
                    }
                },
            )
        }

        composable(ScreenRoute.Login.route) {
            LoginScreen(
                onNavigateToRegister = {
                    navController.navigate(ScreenRoute.Register.route)
                },
                onAuthenticated = {
                    navController.navigate(ScreenRoute.Home.route) {
                        popUpTo(navController.graph.id) { inclusive = true }
                        launchSingleTop = true
                    }
                },
            )
        }

        composable(ScreenRoute.Register.route) {
            RegisterScreen(
                onNavigateBackToLogin = { navController.popBackStack() },
                onRegistered = {
                    navController.navigate(ScreenRoute.Login.route) {
                        popUpTo(ScreenRoute.Login.route) { inclusive = true }
                        launchSingleTop = true
                    }
                },
            )
        }

        composable(ScreenRoute.Home.route) {
            HomeScreen(
                onNavigateToDestination = { destinationRoute ->
                    navController.navigate(destinationRoute)
                },
            )
        }

        composable(ScreenRoute.Clinics.route) {
            ClinicDirectoryScreen(
                onNavigateBack = { navController.popBackStack() },
                onSelectFacility = { facilityId ->
                    navController.navigate(ScreenRoute.FacilityDetails.createRoute(facilityId))
                },
            )
        }

        composable(
            route = ScreenRoute.FacilityDetails.route,
            arguments = listOf(navArgument(ScreenRoute.ARG_FACILITY_ID) { type = NavType.StringType }),
        ) {
            FacilityDetailScreen(
                onNavigateBack = { navController.popBackStack() },
                onBrowseDepartments = { facilityId ->
                    navController.navigate(ScreenRoute.FacilityDepartments.createRoute(facilityId))
                },
                onBrowseFacilityServices = { facilityId ->
                    navController.navigate(ScreenRoute.ServiceCatalog.createRoute(facilityId = facilityId))
                },
                onSelectDepartment = { facilityId, departmentId ->
                    navController.navigate(
                        ScreenRoute.ServiceCatalog.createRoute(
                            facilityId = facilityId,
                            departmentId = departmentId,
                        ),
                    )
                },
                onSelectService = { serviceId ->
                    navController.navigate(ScreenRoute.ServiceDetails.createRoute(serviceId))
                },
            )
        }

        composable(
            route = ScreenRoute.FacilityDepartments.route,
            arguments = listOf(navArgument(ScreenRoute.ARG_FACILITY_ID) { type = NavType.StringType }),
        ) {
            DepartmentListScreen(
                onNavigateBack = { navController.popBackStack() },
                onSelectDepartment = { facilityId, departmentId ->
                    navController.navigate(
                        ScreenRoute.ServiceCatalog.createRoute(
                            facilityId = facilityId,
                            departmentId = departmentId,
                        ),
                    )
                },
            )
        }

        composable(
            route = ScreenRoute.ServiceCatalog.route,
            arguments = listOf(
                navArgument(ScreenRoute.ARG_FACILITY_ID) {
                    type = NavType.StringType
                    nullable = true
                    defaultValue = null
                },
                navArgument(ScreenRoute.ARG_DEPARTMENT_ID) {
                    type = NavType.StringType
                    nullable = true
                    defaultValue = null
                },
            ),
        ) {
            ServiceListScreen(
                onNavigateBack = { navController.popBackStack() },
                onSelectService = { serviceId ->
                    navController.navigate(ScreenRoute.ServiceDetails.createRoute(serviceId))
                },
            )
        }

        composable(
            route = ScreenRoute.ServiceDetails.route,
            arguments = listOf(navArgument(ScreenRoute.ARG_SERVICE_ID) { type = NavType.StringType }),
        ) {
            ServiceDetailScreen(
                onNavigateBack = { navController.popBackStack() },
                onOpenFacility = { facilityId ->
                    navController.navigate(ScreenRoute.FacilityDetails.createRoute(facilityId)) {
                        launchSingleTop = true
                    }
                },
                onBookService = { facilityId, departmentId, serviceId ->
                    navController.navigate(
                        ScreenRoute.BookAppointment.createRoute(
                            facilityId = facilityId,
                            departmentId = departmentId,
                            serviceId = serviceId,
                        ),
                    )
                },
            )
        }

        composable(ScreenRoute.Appointments.route) {
            MyAppointmentsScreen(
                onNavigateBack = { navController.popBackStack() },
                onBookAppointment = {
                    navController.navigate(ScreenRoute.BookAppointment.createRoute())
                },
                onSelectAppointment = { appointmentId ->
                    navController.navigate(ScreenRoute.AppointmentDetails.createRoute(appointmentId))
                },
            )
        }

        composable(
            route = ScreenRoute.AppointmentDetails.route,
            arguments = listOf(navArgument(ScreenRoute.ARG_APPOINTMENT_ID) { type = NavType.StringType }),
        ) {
            AppointmentDetailScreen(
                onNavigateBack = { navController.popBackStack() },
            )
        }

        composable(
            route = ScreenRoute.BookAppointment.route,
            arguments = listOf(
                navArgument(ScreenRoute.ARG_FACILITY_ID) {
                    type = NavType.StringType
                    nullable = true
                    defaultValue = null
                },
                navArgument(ScreenRoute.ARG_DEPARTMENT_ID) {
                    type = NavType.StringType
                    nullable = true
                    defaultValue = null
                },
                navArgument(ScreenRoute.ARG_SERVICE_ID) {
                    type = NavType.StringType
                    nullable = true
                    defaultValue = null
                },
            ),
        ) {
            BookAppointmentScreen(
                onNavigateBack = { navController.popBackStack() },
                onAppointmentBookedOpenDetails = { appointmentId ->
                    navController.navigate(ScreenRoute.AppointmentDetails.createRoute(appointmentId)) {
                        popUpTo(ScreenRoute.BookAppointment.route) { inclusive = true }
                    }
                },
                onViewMyAppointments = {
                    navController.navigate(ScreenRoute.Appointments.route) {
                        popUpTo(ScreenRoute.BookAppointment.route) { inclusive = true }
                        launchSingleTop = true
                    }
                },
            )
        }

        composable(ScreenRoute.QueueStatus.route) {
            QueueStatusPlaceholderScreen(onNavigateBack = { navController.popBackStack() })
        }

        composable(ScreenRoute.WaitTimeEstimate.route) {
            WaitTimeEstimatePlaceholderScreen(onNavigateBack = { navController.popBackStack() })
        }

        composable(ScreenRoute.Notifications.route) {
            NotificationsPlaceholderScreen(onNavigateBack = { navController.popBackStack() })
        }

        composable(ScreenRoute.Profile.route) {
            ProfilePlaceholderScreen(
                onNavigateBack = { navController.popBackStack() },
                onLoggedOut = {
                    navController.navigate(ScreenRoute.Login.route) {
                        popUpTo(navController.graph.id) { inclusive = true }
                        launchSingleTop = true
                    }
                },
            )
        }
    }
}
