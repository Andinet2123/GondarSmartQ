package com.gondarsmartq.patient.core.network

import com.gondarsmartq.patient.data.models.AppointmentCancelRequest
import com.gondarsmartq.patient.data.models.AppointmentCreateRequest
import com.gondarsmartq.patient.data.models.AppointmentRescheduleRequest
import com.gondarsmartq.patient.data.models.AppointmentResponse
import com.gondarsmartq.patient.data.models.AvailabilityQueryResponse
import com.gondarsmartq.patient.data.models.ChangePasswordRequest
import com.gondarsmartq.patient.data.models.DepartmentResponse
import com.gondarsmartq.patient.data.models.FacilityResponse
import com.gondarsmartq.patient.data.models.HealthResponse
import com.gondarsmartq.patient.data.models.LoginRequest
import com.gondarsmartq.patient.data.models.LogoutRequest
import com.gondarsmartq.patient.data.models.MessageResponse
import com.gondarsmartq.patient.data.models.NotificationPreferenceResponse
import com.gondarsmartq.patient.data.models.NotificationPreferenceUpdate
import com.gondarsmartq.patient.data.models.NotificationResponse
import com.gondarsmartq.patient.data.models.PaginatedResponse
import com.gondarsmartq.patient.data.models.PatientQueueTicketResponse
import com.gondarsmartq.patient.data.models.ProviderResponse
import com.gondarsmartq.patient.data.models.QueueCheckInRequest
import com.gondarsmartq.patient.data.models.QueuePositionResponse
import com.gondarsmartq.patient.data.models.RefreshRequest
import com.gondarsmartq.patient.data.models.RegisterRequest
import com.gondarsmartq.patient.data.models.ServiceResponse
import com.gondarsmartq.patient.data.models.TokenPairResponse
import com.gondarsmartq.patient.data.models.UserResponse
import com.gondarsmartq.patient.data.models.WaitingTimeEstimateResponse
import retrofit2.Call
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path
import retrofit2.http.Query

/** Health endpoint actively usable in Phase 4.1 connectivity diagnostics. */
interface HealthApiService {
    @GET("api/v1/health")
    suspend fun getHealth(): HealthResponse
}

/** Auth API contract aligned with Core Backend (integrated in Phase 4.2). */
interface AuthApiService {
    @POST("api/v1/auth/register")
    suspend fun register(@Body request: RegisterRequest): UserResponse

    @POST("api/v1/auth/login")
    suspend fun login(@Body request: LoginRequest): TokenPairResponse

    @POST("api/v1/auth/logout")
    suspend fun logout(@Body request: LogoutRequest): MessageResponse

    @GET("api/v1/auth/me")
    suspend fun getMe(): UserResponse

    @POST("api/v1/auth/change-password")
    suspend fun changePassword(@Body request: ChangePasswordRequest): MessageResponse
}

/**
 * Isolated Retrofit contract bound to a dedicated OkHttpClient without AuthInterceptor or
 * TokenAuthenticator so /auth/refresh never triggers recursive authentication loops.
 */
interface TokenRefreshApiService {
    @POST("api/v1/auth/refresh")
    fun refreshCall(@Body request: RefreshRequest): Call<TokenPairResponse>
}

/** Clinic discovery API contract aligned with Core Backend (facilities, departments, services). */
interface ClinicApiService {
    @GET("api/v1/facilities")
    suspend fun listFacilities(
        @Query("skip") skip: Int = 0,
        @Query("limit") limit: Int = 20,
        @Query("search") search: String? = null,
        @Query("is_active") isActive: Boolean? = true,
    ): PaginatedResponse<FacilityResponse>

    @GET("api/v1/facilities/{facilityId}")
    suspend fun getFacility(
        @Path("facilityId") facilityId: String,
    ): FacilityResponse

    @GET("api/v1/departments")
    suspend fun listDepartments(
        @Query("facility_id") facilityId: String? = null,
        @Query("skip") skip: Int = 0,
        @Query("limit") limit: Int = 50,
        @Query("search") search: String? = null,
        @Query("is_active") isActive: Boolean? = true,
    ): PaginatedResponse<DepartmentResponse>

    @GET("api/v1/departments/{departmentId}")
    suspend fun getDepartment(
        @Path("departmentId") departmentId: String,
    ): DepartmentResponse

    @GET("api/v1/services")
    suspend fun listServices(
        @Query("department_id") departmentId: String? = null,
        @Query("facility_id") facilityId: String? = null,
        @Query("service_type") serviceType: String? = null,
        @Query("skip") skip: Int = 0,
        @Query("limit") limit: Int = 50,
        @Query("search") search: String? = null,
        @Query("is_active") isActive: Boolean? = true,
    ): PaginatedResponse<ServiceResponse>

    @GET("api/v1/services/{serviceId}")
    suspend fun getService(
        @Path("serviceId") serviceId: String,
    ): ServiceResponse

    /** Accessible to PATIENT accounts; returns open slots with embedded provider_id & provider_name. */
    @GET("api/v1/availability")
    suspend fun queryAvailability(
        @Query("date") dateIso: String,
        @Query("facility_id") facilityId: String? = null,
        @Query("department_id") departmentId: String? = null,
        @Query("service_id") serviceId: String? = null,
        @Query("provider_id") providerId: String? = null,
    ): AvailabilityQueryResponse
}

/** Patient appointment API contract aligned with Core Backend (PATIENT only). */
interface AppointmentApiService {
    @POST("api/v1/appointments")
    suspend fun createAppointment(@Body request: AppointmentCreateRequest): AppointmentResponse

    @GET("api/v1/appointments/my")
    suspend fun getMyAppointments(
        @Query("skip") skip: Int = 0,
        @Query("limit") limit: Int = 20,
        @Query("status") status: String? = null,
    ): PaginatedResponse<AppointmentResponse>

    @GET("api/v1/appointments/{appointmentId}")
    suspend fun getAppointment(@Path("appointmentId") appointmentId: String): AppointmentResponse

    @POST("api/v1/appointments/{appointmentId}/cancel")
    suspend fun cancelAppointment(
        @Path("appointmentId") appointmentId: String,
        @Body request: AppointmentCancelRequest,
    ): AppointmentResponse

    @POST("api/v1/appointments/{appointmentId}/reschedule")
    suspend fun rescheduleAppointment(
        @Path("appointmentId") appointmentId: String,
        @Body request: AppointmentRescheduleRequest,
    ): AppointmentResponse
}

/** Patient queue & AI wait-time API contract (UI integration scheduled for Phase 4.3/4.4). */
interface QueueApiService {
    @POST("api/v1/queue/check-in")
    suspend fun checkIn(@Body request: QueueCheckInRequest): PatientQueueTicketResponse

    @GET("api/v1/queue/my")
    suspend fun getMyQueueTickets(): List<PatientQueueTicketResponse>

    @GET("api/v1/queue/my/position")
    suspend fun getMyQueuePosition(
        @Query("ticket_id") ticketId: String? = null,
    ): QueuePositionResponse

    @GET("api/v1/queue/my/estimate")
    suspend fun getMyWaitEstimate(
        @Query("ticket_id") ticketId: String? = null,
    ): WaitingTimeEstimateResponse
}

/** Patient notification & SMS consent API contract (UI integration scheduled for Phase 4.4). */
interface NotificationApiService {
    @GET("api/v1/notifications/my")
    suspend fun getMyNotifications(
        @Query("skip") skip: Int = 0,
        @Query("limit") limit: Int = 20,
    ): PaginatedResponse<NotificationResponse>

    @GET("api/v1/notifications/my/preferences")
    suspend fun getMyPreferences(): NotificationPreferenceResponse

    @PUT("api/v1/notifications/my/preferences")
    suspend fun updateMyPreferences(
        @Body request: NotificationPreferenceUpdate,
    ): NotificationPreferenceResponse
}
