package com.gondarsmartq.patient

import com.gondarsmartq.patient.core.common.AppError
import com.gondarsmartq.patient.core.common.AppResult
import com.gondarsmartq.patient.core.common.DateTimeFormatterUtil
import com.gondarsmartq.patient.core.network.AppointmentApiService
import com.gondarsmartq.patient.core.network.ClinicApiService
import com.gondarsmartq.patient.data.models.AppointmentStatus
import com.gondarsmartq.patient.data.remote.RemoteAppointmentDataSource
import com.gondarsmartq.patient.data.repositories.AppointmentRepositoryImpl
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.time.Instant
import java.time.LocalDate

class AppointmentRepositoryAndDateTimeTest {

    private lateinit var server: MockWebServer
    private lateinit var repository: AppointmentRepositoryImpl
    private val json = Json { ignoreUnknownKeys = true; explicitNulls = false }

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()

        val retrofit = Retrofit.Builder()
            .baseUrl(server.url("/"))
            .client(OkHttpClient.Builder().build())
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()

        repository = AppointmentRepositoryImpl(
            RemoteAppointmentDataSource(
                clinicApiService = retrofit.create(ClinicApiService::class.java),
                appointmentApiService = retrofit.create(AppointmentApiService::class.java),
            ),
        )
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    @Test
    fun `queryAvailability parses live slots and emergency notice accurately`() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "date": "2026-12-05",
                      "timezone": "Africa/Addis_Ababa",
                      "emergency_notice": null,
                      "slots": [
                        {
                          "provider_id": "prov-1",
                          "provider_name": "Dr. Mekonnen",
                          "department_id": "dept-1",
                          "facility_id": "fac-1",
                          "start_at_clinic": "2026-12-05T09:00:00+03:00",
                          "end_at_clinic": "2026-12-05T09:20:00+03:00",
                          "start_at_utc": "2026-12-05T06:00:00Z",
                          "slot_duration_minutes": 20
                        }
                      ]
                    }
                    """.trimIndent(),
                ),
        )

        val result = repository.queryAvailability(
            dateIso = "2026-12-05",
            facilityId = "fac-1",
            departmentId = "dept-1",
            serviceId = "svc-1",
        )

        val recorded = server.takeRequest()
        assertTrue(recorded.path!!.startsWith("/api/v1/availability?"))
        assertTrue(recorded.path!!.contains("date=2026-12-05"))
        assertTrue(recorded.path!!.contains("facility_id=fac-1"))
        assertTrue(recorded.path!!.contains("department_id=dept-1"))
        assertTrue(recorded.path!!.contains("service_id=svc-1"))

        assertTrue(result is AppResult.Success)
        val data = (result as AppResult.Success).data
        assertEquals("Africa/Addis_Ababa", data.timezone)
        assertEquals(1, data.slots.size)
        assertEquals("Dr. Mekonnen", data.slots.first().providerName)
        assertEquals(20, data.slots.first().slotDurationMinutes)
    }

    @Test
    fun `bookAppointment sends backend request contract and maps audit logs and BOOKED status`() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(201)
                .setBody(sampleAppointmentJson(status = "BOOKED", withAudit = true)),
        )

        val result = repository.bookAppointment(
            facilityId = "fac-1",
            departmentId = "dept-1",
            serviceId = "svc-1",
            providerId = "prov-1",
            scheduledAtIso = "2026-12-05T09:00:00+03:00",
            patientNotes = "Morning headache",
        )

        val recorded = server.takeRequest()
        assertEquals("POST", recorded.method)
        assertEquals("/api/v1/appointments", recorded.path)
        val body = recorded.body.readUtf8()
        assertTrue(body.contains("\"facility_id\":\"fac-1\""))
        assertTrue(body.contains("\"provider_id\":\"prov-1\""))
        assertTrue(body.contains("\"scheduled_at\":\"2026-12-05T09:00:00+03:00\""))
        assertTrue(body.contains("\"patient_notes\":\"Morning headache\""))

        assertTrue(result is AppResult.Success)
        val appt = (result as AppResult.Success).data
        assertEquals("GSQ-20261205-1001", appt.referenceNumber)
        assertEquals(AppointmentStatus.BOOKED, appt.status)
        assertTrue(appt.canCancel)
        assertTrue(appt.canReschedule)
        assertEquals(1, appt.auditLogs.size)
        assertEquals("BOOKED", appt.auditLogs.first().action)
    }

    @Test
    fun `bookAppointment surfaces HTTP 409 slot conflict message`() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(409)
                .setBody("""{"detail":"Selected provider time slot is already booked."}"""),
        )

        val result = repository.bookAppointment(
            facilityId = "fac-1",
            departmentId = "dept-1",
            serviceId = "svc-1",
            providerId = "prov-1",
            scheduledAtIso = "2026-12-05T09:00:00+03:00",
        )

        assertTrue(result is AppResult.Error)
        val error = (result as AppResult.Error).error as AppError.HttpError
        assertEquals(409, error.statusCode)
        assertTrue(error.userMessage.contains("already booked"))
    }

    @Test
    fun `getMyAppointments cancel and reschedule call exact backend endpoints`() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "items": [${sampleAppointmentJson(status = "CONFIRMED", withAudit = false)}],
                      "total": 1,
                      "skip": 0,
                      "limit": 20
                    }
                    """.trimIndent(),
                ),
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(sampleAppointmentJson(status = "BOOKED", withAudit = true)),
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(sampleAppointmentJson(status = "CANCELLED", withAudit = true)),
        )

        val listRes = repository.getMyAppointments(skip = 0, limit = 20, status = AppointmentStatus.CONFIRMED)
        assertTrue(listRes is AppResult.Success)
        assertEquals(1, (listRes as AppResult.Success).data.items.size)
        val listReq = server.takeRequest()
        assertTrue(listReq.path!!.contains("status=CONFIRMED"))

        val rescheduleRes = repository.rescheduleAppointment(
            appointmentId = "appt-1",
            providerId = "prov-2",
            scheduledAtIso = "2026-12-06T10:00:00+03:00",
            reason = "Need morning slot",
        )
        assertTrue(rescheduleRes is AppResult.Success)
        val reschReq = server.takeRequest()
        assertEquals("/api/v1/appointments/appt-1/reschedule", reschReq.path)
        assertTrue(reschReq.body.readUtf8().contains("\"provider_id\":\"prov-2\""))

        val cancelRes = repository.cancelAppointment(
            appointmentId = "appt-1",
            cancellationReason = "Cannot travel today",
        )
        assertTrue(cancelRes is AppResult.Success)
        assertFalse((cancelRes as AppResult.Success).data.canCancel)
        val cancelReq = server.takeRequest()
        assertEquals("/api/v1/appointments/appt-1/cancel", cancelReq.path)
        assertTrue(cancelReq.body.readUtf8().contains("\"cancellation_reason\":\"Cannot travel today\""))
    }

    @Test
    fun `DateTimeFormatterUtil enforces Africa Addis Ababa dates and slot range formatting`() {
        val refToday = LocalDate.of(2026, 12, 5)
        assertTrue(DateTimeFormatterUtil.isPastClinicDate(LocalDate.of(2026, 12, 4), refToday))
        assertFalse(DateTimeFormatterUtil.isPastClinicDate(refToday, refToday))
        assertFalse(DateTimeFormatterUtil.isPastClinicDate(LocalDate.of(2026, 12, 6), refToday))

        val now = Instant.parse("2026-12-05T06:30:00Z")
        assertTrue(DateTimeFormatterUtil.isSlotInFuture("2026-12-05T07:00:00Z", now))
        assertFalse(DateTimeFormatterUtil.isSlotInFuture("2026-12-05T06:00:00Z", now))

        val range = DateTimeFormatterUtil.formatClinicTimeRange(
            startIso = "2026-12-05T09:00:00+03:00",
            endIso = "2026-12-05T09:20:00+03:00",
        )
        assertNotNull(range)
        assertTrue(range.contains("09:00 AM"))
        assertTrue(range.contains("09:20 AM"))
    }

    private fun sampleAppointmentJson(status: String, withAudit: Boolean): String {
        val auditJson = if (withAudit) {
            """
            [
              {
                "id": "log-1",
                "changed_by_user_id": "patient-1",
                "action": "BOOKED",
                "from_status": null,
                "to_status": "$status",
                "previous_provider_id": null,
                "previous_scheduled_at": null,
                "notes": "Patient booked via mobile",
                "created_at": "2026-12-01T08:00:00Z"
              }
            ]
            """.trimIndent()
        } else {
            "[]"
        }
        return """
            {
              "id": "appt-1",
              "reference_number": "GSQ-20261205-1001",
              "patient_id": "patient-1",
              "patient_name": "Abebe Bikila",
              "facility_id": "fac-1",
              "facility_name": "Gondar Poly Clinic",
              "department_id": "dept-1",
              "department_name": "General Medicine",
              "service_id": "svc-1",
              "service_name": "General Consultation",
              "provider_id": "prov-1",
              "provider_name": "Dr. Mekonnen",
              "scheduled_at": "2026-12-05T06:00:00Z",
              "scheduled_end_at": "2026-12-05T06:20:00Z",
              "scheduled_at_clinic": "2026-12-05T09:00:00+03:00",
              "patient_notes": "Morning headache",
              "status": "$status",
              "cancellation_reason": ${if (status == "CANCELLED") "\"Cannot travel today\"" else "null"},
              "cancelled_at": ${if (status == "CANCELLED") "\"2026-12-04T12:00:00Z\"" else "null"},
              "checked_in_at": null,
              "completed_at": null,
              "created_at": "2026-12-01T08:00:00Z",
              "updated_at": "2026-12-01T08:00:00Z",
              "audit_logs": $auditJson
            }
        """.trimIndent()
    }
}
