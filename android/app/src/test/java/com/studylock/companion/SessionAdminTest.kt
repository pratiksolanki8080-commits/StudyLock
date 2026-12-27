package com.studylock.companion

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SessionAdminTest {
    @Test fun requestedGuardStaysActiveWhilePhoneTimerRuns() {
        assertTrue(guardShouldStayActive(monitoring = true, requested = true, expired = false))
    }

    @Test fun endingOrExpiringTheSessionAllowsRecovery() {
        assertFalse(guardShouldStayActive(monitoring = false, requested = true, expired = false))
        assertFalse(guardShouldStayActive(monitoring = true, requested = true, expired = true))
        assertFalse(guardShouldStayActive(monitoring = true, requested = false, expired = false))
    }
}
