package com.gondarsmartq.patient.core.common

import java.time.Instant
import java.time.LocalDate
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

object DateTimeFormatterUtil {
    val clinicZone: ZoneId = ZoneId.of(AppConstants.CLINIC_TIMEZONE)
    private val dateTimeFormatter: DateTimeFormatter =
        DateTimeFormatter.ofPattern("MMM dd, yyyy · hh:mm a", Locale.US)
    private val timeOnlyFormatter: DateTimeFormatter =
        DateTimeFormatter.ofPattern("hh:mm a", Locale.US)
    private val dateFormatter: DateTimeFormatter =
        DateTimeFormatter.ofPattern("MMM dd, yyyy", Locale.US)
    private val dayLabelFormatter: DateTimeFormatter =
        DateTimeFormatter.ofPattern("EEE, MMM dd", Locale.US)

    fun clinicTodayDate(): LocalDate = LocalDate.now(clinicZone)

    fun isPastClinicDate(date: LocalDate, referenceToday: LocalDate = clinicTodayDate()): Boolean =
        date.isBefore(referenceToday)

    fun isSlotInFuture(slotStartIso: String, nowUtc: Instant = Instant.now()): Boolean =
        parseToInstant(slotStartIso)?.isAfter(nowUtc) ?: false

    fun parseToInstant(isoTimestamp: String): Instant? = runCatching {
        OffsetDateTime.parse(isoTimestamp).toInstant()
    }.recoverCatching {
        Instant.parse(isoTimestamp)
    }.getOrNull()

    fun formatInstantToClinicTime(isoTimestamp: String): String {
        val instant = parseToInstant(isoTimestamp) ?: return isoTimestamp
        return instant.atZone(clinicZone).format(dateTimeFormatter)
    }

    fun formatClinicTimeRange(startIso: String, endIso: String): String {
        val start = parseToInstant(startIso)?.atZone(clinicZone) ?: return startIso
        val end = parseToInstant(endIso)?.atZone(clinicZone) ?: return start.format(timeOnlyFormatter)
        return "${start.format(timeOnlyFormatter)} – ${end.format(timeOnlyFormatter)}"
    }

    fun formatIsoDate(isoDate: String): String {
        return runCatching {
            LocalDate.parse(isoDate).format(dateFormatter)
        }.getOrDefault(isoDate)
    }

    fun formatClinicDayChip(date: LocalDate): String = date.format(dayLabelFormatter)
}
