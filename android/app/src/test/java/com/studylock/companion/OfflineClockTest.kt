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

    @Test fun pairedPhoneOwnsDeadlineEvenAfterPcEndsOrReconnects() {
        val snapshot = OfflineClock.sync(state(1200), 0, 60, 0)
        val locked = OfflineClock.start(5000, 60, 4, snapshot)
        assertEquals(1205000L, locked.deadline)
        val detached = locked.withContact(6000, false).withContact(7000, true)
        assertFalse(detached.online(7001))
        assertFalse(detached.expired(1204999, 4))
        val online = locked.withContact(1204999, false)
        assertTrue(online.online(1205000))
        assertTrue(online.expired(1205000, 4))
        assertEquals(locked.deadline, online.deadline)
        assertTrue(locked.expired(5001, 5))
    }

    @Test fun standaloneAndFlowtimeUseChosenDurationOnce() {
        for (snapshot in listOf(null, OfflineClock.sync(state(300, "flowtime"), 0, 1, 0))) {
            val clock = OfflineClock.start(1000, 25, 2, snapshot)
            assertEquals(1501000L, clock.deadline)
            assertFalse(clock.expired(1500999, 2))
            assertTrue(clock.withContact(1500999, false).expired(1501000, 2))
        }
    }
}
