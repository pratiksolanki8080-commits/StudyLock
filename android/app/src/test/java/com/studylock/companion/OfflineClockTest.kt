package com.studylock.companion

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class OfflineClockTest {
    private fun state(left: Int, mode: String = "countdown") =
        JSONObject().put("ok", true).put("mode", mode)
            .put("now_unix", 1750000000).put("end_unix", 1750000000 + left)

    @Test fun laptopOffDoesNotUnlockOrRestartTheCountdown() {
        val clock = OfflineClock.sync(state(1200), 1000, 15, 7)
        assertTrue(clock.online(2000))
        assertFalse(clock.online(10001))
        assertEquals(600000L, clock.remaining(601000))
        assertFalse(clock.expired(1200999, 7))
        assertTrue(clock.expired(1201000, 7))
    }

    @Test fun offlineFlowtimeIsBoundedFromLastSync() {
        val clock = OfflineClock.sync(state(43200, "flowtime"), 5000, 45, 4)
        assertTrue(clock.flow)
        assertFalse(clock.expired(2704999, 4))
        assertTrue(clock.expired(2705000, 4))
    }

    @Test fun noInitialContactStillGetsLocalProtection() {
        val clock = OfflineClock.initial(300, 30, 2)
        assertFalse(clock.online(300))
        assertFalse(clock.expired(1800299, 2))
        assertTrue(clock.expired(1800300, 2))
    }

    @Test fun reconnectResyncsAnExtendedTimerAndPreservesOnlineBreaks() {
        val before = OfflineClock.sync(state(600), 0, 60, 3)
        val after = OfflineClock.sync(state(550), 200000, 60, 3)
        assertTrue(before.expired(610000, 3))
        assertFalse(after.expired(610000, 3))
        val rest = OfflineClock.sync(state(-5).put("paused", true), 800000, 60, 3)
        assertFalse(rest.expired(801000, 3))
        assertTrue(rest.expired(809000, 3))
    }

    @Test fun persistedTimerSurvivesServiceRecreationButNotNewBoot() {
        val clock = OfflineClock.sync(state(900), 100, 60, 2)
        val restored = OfflineClock(clock.deadline, clock.contact, clock.flow, clock.boot)
        assertFalse(restored.expired(50000, 2))
        assertTrue(restored.expired(50000, 3))
    }

    @Test fun malformedRepliesDoNotSupplyNewTimers() {
        for (reply in listOf(JSONObject(), state(30).put("ok", false), state(20,"bad"),
            state(30).apply { remove("now_unix") })) {
            assertTrue(runCatching { OfflineClock.sync(reply, 500, 60, 3) }.isFailure)
        }
    }
}
