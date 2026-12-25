package com.studylock.companion

import java.net.URI
import org.junit.Assert.*
import org.junit.Test

class StrictSessionTest {
    private val bookmarks = setOf("archive.org")
    private val blocks = setOf("archive.org/details/example")

    @Test fun allowSiblingsButRejectBlockedPageAndChildren() {
        val base = URI("https://archive.org/")
        for (path in listOf("details/example", "details/example/", "/details/example?tracking=1",
            "details/example#chapter", "details/example/file", "details/%65xample",
            "details%2Fexample", "details//example", "/book/%2e%2e/details/example",
            "/details/%2565xample", "https://other.example.org/details/example")) {
            assertFalse(path, StudyRules.permits(base.resolve(path), bookmarks, blocks))
        }
        for (path in listOf("details/examples", "details/example-2", "details/school", "/")) {
            assertTrue(path, StudyRules.permits(base.resolve(path), bookmarks, blocks))
        }
    }

    @Test fun exactModeRefusesOtherPagesAndChangedQuery() {
        val start = URI("https://archive.org/details/lesson?a=2&b=3")
        val pages = setOf(start.toString())
        assertTrue(StudyRules.permits(start.resolve("#section"), pages, blocks, true))
        assertTrue(StudyRules.permits(URI("https://archive.org/details/lesson?b=3&a=2"), pages, blocks, true))
        for (path in listOf("/details/next", "/details/lesson?b=3", "/details/lesson",
            "/details/lesson?a=2&b=3&extra=1", "//www.archive.org/details/lesson?a=2&b=3")) {
            assertFalse(StudyRules.permits(start.resolve(path), pages, blocks, true))
        }
        assertFalse(StudyRules.permits(start, pages, setOf("archive.org/details"), true))
    }

    @Test fun queryBasedPageBlock() {
        val restricted = setOf("archive.org/watch?id=6")
        assertFalse(StudyRules.permits(URI("https://archive.org/watch?t=10&id=6"), bookmarks, restricted))
        assertTrue(StudyRules.permits(URI("https://archive.org/watch?id=61"), bookmarks, restricted))
    }

    @Test fun vpnScopeKeepsSystemAndCompanionOut() {
        for (pkg in listOf("self", "launcher", "com.android.settings", "")) {
            assertFalse(StudyRules.pauseNetwork(pkg, "self", "launcher", false))
        }
        assertFalse(StudyRules.pauseNetwork("dialer", "self", null, true))
        assertTrue(StudyRules.pauseNetwork("browser", "self", "launcher", false))
    }

    @Test fun passwordIsSessionSpecific() {
        val secret = "focus partner".toCharArray()
        val saved = SessionPassword.create(secret)
        assertFalse(saved.contains("focus partner"))
        assertNotEquals(saved, SessionPassword.create(secret))
        assertTrue(SessionPassword.matches(secret, saved))
        assertFalse(SessionPassword.matches("wrong guess".toCharArray(), saved))
        assertFalse(SessionPassword.matches(secret, "invalid"))
        assertFalse(SessionPassword.matches(secret, ""))
        for (weak in listOf("", "short", "      ")) {
            assertThrows(IllegalArgumentException::class.java) { SessionPassword.create(weak.toCharArray()) }
        }
    }
}
