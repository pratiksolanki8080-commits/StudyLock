package com.studylock.companion

import org.junit.Assert.*
import org.junit.Test
import java.net.URI

class PhonePolicyTest {
    @Test fun essentialsCannotBeDeselected() {
        for (pkg in listOf("com.google.android.gm", "com.google.android.apps.messaging",
            "com.samsung.android.dialer", "com.android.calculator2",
            "com.google.android.calendar", "com.sec.android.app.clockpackage")) {
            assertTrue(StudyRules.accepted(pkg, emptySet(), false))
        }
        assertFalse(StudyRules.accepted("fake.com.google.android.gm", emptySet(), false))
    }
    @Test fun geminiIncludesItsHostOnlyWhileChosen() {
        val allow = setOf(PhonePolicy.GEMINI)
        assertTrue(StudyRules.accepted(PhonePolicy.GOOGLE, allow, false))
        assertFalse(StudyRules.accepted(PhonePolicy.GOOGLE, emptySet(), false))
        assertFalse(StudyRules.accepted(PhonePolicy.YOUTUBE, allow, false))
        assertFalse(StudyRules.accepted(PhonePolicy.GOOGLE + ".other", allow, false))
    }
    @Test fun shortVideosOnly() {
        for (path in listOf("m.youtube.com/shorts/1", "youtube.com/%73horts", "www.instagram.com/reel/abc", "instagram.com/reels/")) {
            assertTrue(PhonePolicy.isFeed(URI("https://$path")))
        }
        for (path in listOf("youtube.com/watch?v=123", "notyoutube.com/shorts", "instagram.com/direct", "school.edu/reels")) {
            assertFalse(PhonePolicy.isFeed(URI("https://$path")))
        }
        assertTrue(PhonePolicy.markers("com.google.android.gm").isEmpty())
    }
}
