package com.gondarsmartq.patient

import com.gondarsmartq.patient.core.common.DateTimeFormatterUtil
import com.gondarsmartq.patient.core.common.InputValidators
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ValidatorsAndDateTimeTest {

    @Test
    fun `phone validation and normalization accept Ethiopian local, landline, and E164 formats`() {
        assertNull(InputValidators.validatePhoneNumber("+251911223344"))
        assertNull(InputValidators.validatePhoneNumber("0911223344"))
        assertNull(InputValidators.validatePhoneNumber("0581112233"))
        assertNull(InputValidators.validatePhoneNumber("251911223344"))
        assertNotNull(InputValidators.validatePhoneNumber("12345"))

        assertEquals("+251911223344", InputValidators.normalizeEthiopianPhone("0911 223-344"))
        assertEquals("+251581112233", InputValidators.normalizeEthiopianPhone("0581112233"))
        assertEquals("+251911223344", InputValidators.normalizeEthiopianPhone("+251911223344"))
    }

    @Test
    fun `registration validators enforce backend password complexity and confirmation rules`() {
        assertNull(InputValidators.validateFullName("Selamawit Bekele"))
        assertNotNull(InputValidators.validateFullName("A"))

        assertNull(InputValidators.validateOptionalEmail(""))
        assertNull(InputValidators.validateOptionalEmail("patient@uog.edu.et"))
        assertNotNull(InputValidators.validateOptionalEmail("not-an-email"))

        // Must have 8..128 chars, >= 1 letter AND >= 1 digit
        assertNotNull(InputValidators.validatePassword("short1"))
        assertNotNull(InputValidators.validatePassword("OnlyLettersPassword"))
        assertNotNull(InputValidators.validatePassword("1234567890"))
        assertNull(InputValidators.validatePassword("StrongPass123"))

        assertNotNull(InputValidators.validatePasswordConfirm("StrongPass123", "Different123"))
        assertNull(InputValidators.validatePasswordConfirm("StrongPass123", "StrongPass123"))
    }

    @Test
    fun `DateTimeFormatterUtil converts UTC instants to Africa_Addis_Ababa time`() {
        val formatted = DateTimeFormatterUtil.formatInstantToClinicTime("2026-11-29T06:30:00Z")
        assertTrue(formatted.contains("Nov 29, 2026"))
        assertTrue(formatted.contains("09:30 AM"))

        assertEquals("Nov 29, 2026", DateTimeFormatterUtil.formatIsoDate("2026-11-29"))
    }
}
