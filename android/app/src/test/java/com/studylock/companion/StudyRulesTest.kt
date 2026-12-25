package com.studylock.companion

import java.net.URI
import org.junit.Assert.*
import org.junit.Test

class StudyRulesTest {
    private val sites = setOf("docs.example.org/start")
    @Test fun onlyExplicitHosts() {
        val uri = StudyRules.bookmark("docs.example.org/start")!!
        assertTrue(StudyRules.permits(uri.resolve("/notes"), sites))
        assertTrue(StudyRules.permits(URI("https://DOCS.EXAMPLE.ORG:443"), sites))
        for (url in listOf("https://other.example.org", "https://docs.example.org.test",
            "https://docs.example.org@other.example.org", "http://docs.example.org",
            "https://docs.example.org:444", "file:///etc/test", "javascript:alert(1)",
            "https://other.example.org@docs.example.org", "//other.example.org/path")) {
            assertFalse(url, StudyRules.permits(uri.resolve(url), sites))
        }
        assertFalse(StudyRules.permits(uri, emptySet()))
    }

    @Test fun rejectInvalidBookmarks() {
        for (value in listOf("", "http://example.com", "data:text/html,hello", "localhost",
                "127.0.0.1", "https://a.com\\@example.com", "https://a.com:8080")) {
            assertNull(value, StudyRules.bookmark(value))
        }
    }

    @Test fun appRulesAreScopedToTheSession() {
        val chosen = setOf("study.notes")
        assertTrue(StudyRules.accepted("study.notes", chosen, false))
        assertFalse(StudyRules.accepted("study.notes.other", chosen, false))
        assertTrue(StudyRules.accepted("phone", chosen, true))
        assertTrue(StudyRules.redirect(true, StudyRules.LIST, true, false))
        assertFalse(StudyRules.redirect(false, StudyRules.LIST, true, false))
        assertFalse(StudyRules.redirect(true, StudyRules.PIN, true, false))
        assertFalse(StudyRules.redirect(true, StudyRules.ALERT, true, false))
        assertFalse(StudyRules.redirect(true, StudyRules.LIST, true, true))
        assertFalse(StudyRules.redirect(true, StudyRules.LIST, false, false))
    }
}
