package com.studylock.companion

import com.studylock.companion.Attention.State
import org.junit.Assert.assertEquals
import org.junit.Test

class AttentionTest {
    private val attention = Attention()
    private fun sample(pkg: String, resumed: Boolean = false, allowed: Boolean = false) =
        attention.sample(false, resumed, pkg, allowed, true)

    @Test fun resumedCompanionOverridesStaleOrMissingUsageEvents() {
        for (pkg in listOf("browser", "browser", "", "")) {
            assertEquals(State.STUDY, sample(pkg, resumed = true))
        }
    }

    @Test fun emptyAndTransientEventsDoNotRing() {
        assertEquals(State.CHECKING, sample(""))
        assertEquals(State.UNKNOWN, sample(""))
        assertEquals(State.CHECKING, sample("browser"))
        assertEquals(State.STUDY, sample("calculator", allowed = true))
        assertEquals(State.CHECKING, sample("browser"))
        assertEquals(State.AWAY, sample("browser"))
        assertEquals(State.STUDY, sample("reader", resumed = true))
    }

    @Test fun standbyAndDisabledMonitoringResetSuspicion() {
        assertEquals(State.CHECKING, sample("browser"))
        assertEquals(State.STANDBY, attention.sample(true, false, "browser", false, true))
        assertEquals(State.CHECKING, sample("browser"))
        assertEquals(State.STUDY, attention.sample(false, false, "browser", false, false))
    }
}
