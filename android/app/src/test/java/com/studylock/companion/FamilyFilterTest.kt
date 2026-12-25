package com.studylock.companion

import org.junit.Assert.*
import org.junit.Test

class FamilyFilterTest {
    private fun answer(ip: String, type: Int = 1) =
        """{"Status":0,"Answer":[{"type":$type,"data":"$ip"}]}"""

    @Test fun cleanHostAndIpv6Fallback() {
        FamilyFilter.check("school.edu") { host, type ->
            assertEquals("school.edu", host)
            assertEquals(1, type)
            answer("192.0.2.1")
        }
        FamilyFilter.check("school.edu") { _, type ->
            if (type == 1) """{"Status":0}""" else answer("2001:db8::1", 28)
        }
    }

    @Test fun blockedAndUnknownDomainsStayClosed() {
        for (json in listOf(answer("0.0.0.0"), answer("::", 28), """{"Status":3}""",
                """{"Status":0}""", "not json")) {
            assertThrows(FamilyFilter.Denied::class.java) {
                FamilyFilter.check("school.edu") { _, _ -> json }
            }
        }
        assertThrows(FamilyFilter.Denied::class.java) {
            FamilyFilter.check("school.edu") { _, _ -> throw java.io.IOException() }
        }
    }

    @Test fun neverForwardPathsOrPairingAddresses() {
        for (bad in listOf("school.edu/test", "school.edu?token=x", "192.168.1.1")) {
            assertThrows(FamilyFilter.Denied::class.java) {
                FamilyFilter.check(bad) { _, _ -> throw AssertionError("Unexpected lookup") }
            }
        }
    }
}
